"""Tests du back-office d'administration intégré."""

import shutil
import tempfile
from datetime import timedelta
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import AuditLog
from imports.models import ImportBatch
from organisation.models import Direction, Service
from pta.models import Activite, Exercice, ObjectifGlobal, ObjectifSpecifique

MOT_DE_PASSE_SOLIDE = "MotDePasseSolide2026!"


def creer_utilisateur(username, role=User.Role.CHEF_SERVICE, service=None, **extra):
    return User.objects.create_user(
        username=username,
        password="motdepasse123",
        role=role,
        service=service,
        nom_complet=extra.pop("nom_complet", username.title()),
        **extra,
    )


class AccesAdministrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.direction = Direction.objects.create(code="DGM", nom="Direction Générale")
        cls.service = Service.objects.create(
            direction=cls.direction, code="SMO", nom="Météorologie Opérationnelle"
        )
        cls.admin = creer_utilisateur("admin", role=User.Role.ADMIN)
        cls.superuser = User.objects.create_superuser(
            username="root", password="root12345", role=User.Role.ADMIN
        )
        cls.directeur = creer_utilisateur("directeur", role=User.Role.DIRECTEUR)
        cls.chef = creer_utilisateur("smo", service=cls.service)

    def test_anonyme_redirige_vers_la_connexion(self):
        response = self.client.get(reverse("administration:comptes"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_directeur_et_chef_refuses(self):
        for utilisateur in (self.directeur, self.chef):
            self.client.force_login(utilisateur)
            for url in (
                reverse("administration:comptes"),
                reverse("administration:structure"),
                reverse("administration:exercices"),
                reverse("administration:journal"),
                reverse("administration:imports"),
            ):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_admin_accede_a_toutes_les_sections(self):
        self.client.force_login(self.admin)
        for url in (
            reverse("administration:comptes"),
            reverse("administration:compte_create"),
            reverse("administration:structure"),
            reverse("administration:direction_create"),
            reverse("administration:service_create"),
            reverse("administration:exercices"),
            reverse("administration:exercice_create"),
            reverse("administration:journal"),
            reverse("administration:imports"),
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_superuser_accede_a_l_administration_metier(self):
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(reverse("administration:comptes")).status_code, 200)


class NavigationAdministrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        direction = Direction.objects.create(code="DGM", nom="Direction Générale")
        cls.service = Service.objects.create(
            direction=direction, code="SMO", nom="Météorologie Opérationnelle"
        )
        cls.admin = creer_utilisateur("admin", role=User.Role.ADMIN)
        cls.superuser = User.objects.create_superuser(
            username="root", password="root12345", role=User.Role.ADMIN
        )
        cls.chef = creer_utilisateur("smo", service=cls.service)

    def test_lien_administration_visible_pour_admin_seulement(self):
        self.client.force_login(self.admin)
        contenu = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn(reverse("administration:comptes"), contenu)

        self.client.force_login(self.chef)
        contenu = self.client.get(reverse("dashboard")).content.decode()
        self.assertNotIn(reverse("administration:comptes"), contenu)

    def test_ancien_lien_admin_absent_de_la_barre_laterale(self):
        self.client.force_login(self.superuser)
        contenu = self.client.get(reverse("dashboard")).content.decode()
        self.assertNotIn('href="/admin/"', contenu)

    def test_accueil_administration_supprime(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/administration/").status_code, 404)

    def test_menu_admin_sans_vue_ensemble(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("administration:comptes"))
        self.assertNotContains(response, "Vue d'ensemble")

    def test_interface_technique_django_supprimee(self):
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get("/admin/").status_code, 404)
        contenu = self.client.get(reverse("administration:comptes")).content.decode()
        self.assertNotIn("Administration technique Django", contenu)
        self.assertNotIn('href="/admin/"', contenu)


class ComptesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.direction = Direction.objects.create(code="DGM", nom="Direction Générale")
        cls.service = Service.objects.create(
            direction=cls.direction, code="SMO", nom="Météorologie Opérationnelle"
        )
        cls.autre_service = Service.objects.create(
            direction=cls.direction, code="SCM", nom="Climatologie"
        )
        cls.admin = creer_utilisateur("admin", role=User.Role.ADMIN)
        cls.admin2 = creer_utilisateur("admin2", role=User.Role.ADMIN)

    def setUp(self):
        self.client.force_login(self.admin)

    def test_tableau_comptes_en_ecriture_simple(self):
        inactif = creer_utilisateur("inactif", service=self.autre_service)
        inactif.is_active = False
        inactif.save(update_fields=["is_active"])
        response = self.client.get(reverse("administration:comptes"))
        self.assertContains(response, "etat-simple--actif")
        self.assertContains(response, "etat-simple--inactif")
        self.assertNotContains(response, "badge-soft")

    def test_creation_compte_chef_avec_mot_de_passe_chiffre(self):
        response = self.client.post(
            reverse("administration:compte_create"),
            {
                "nom_complet": "Rakoto Jean",
                "username": "rakoto",
                "email": "rakoto@meteo.mg",
                "role": User.Role.CHEF_SERVICE,
                "service": self.service.pk,
                "is_active": "on",
                "mot_de_passe": MOT_DE_PASSE_SOLIDE,
                "confirmation": MOT_DE_PASSE_SOLIDE,
            },
        )
        self.assertRedirects(response, reverse("administration:comptes"))
        utilisateur = User.objects.get(username="rakoto")
        self.assertTrue(utilisateur.check_password(MOT_DE_PASSE_SOLIDE))
        self.assertEqual(utilisateur.service, self.service)
        self.assertTrue(
            AuditLog.objects.filter(
                action="creation", entite="utilisateur", entite_id=str(utilisateur.pk)
            ).exists()
        )

    def test_creation_chef_sans_service_refusee(self):
        response = self.client.post(
            reverse("administration:compte_create"),
            {
                "nom_complet": "Sans Service",
                "username": "sansservice",
                "role": User.Role.CHEF_SERVICE,
                "is_active": "on",
                "mot_de_passe": MOT_DE_PASSE_SOLIDE,
                "confirmation": MOT_DE_PASSE_SOLIDE,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="sansservice").exists())

    def test_creation_directeur_ignore_le_service(self):
        self.client.post(
            reverse("administration:compte_create"),
            {
                "nom_complet": "Directeur Test",
                "username": "directeur",
                "role": User.Role.DIRECTEUR,
                "service": self.service.pk,
                "is_active": "on",
                "mot_de_passe": MOT_DE_PASSE_SOLIDE,
                "confirmation": MOT_DE_PASSE_SOLIDE,
            },
        )
        directeur = User.objects.get(username="directeur")
        self.assertIsNone(directeur.service)

    def test_deuxieme_chef_pour_le_meme_service_refuse(self):
        creer_utilisateur("chef1", service=self.service)
        response = self.client.post(
            reverse("administration:compte_create"),
            {
                "nom_complet": "Chef Deux",
                "username": "chef2",
                "role": User.Role.CHEF_SERVICE,
                "service": self.service.pk,
                "is_active": "on",
                "mot_de_passe": MOT_DE_PASSE_SOLIDE,
                "confirmation": MOT_DE_PASSE_SOLIDE,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Un compte chef de service existe déjà")
        self.assertFalse(User.objects.filter(username="chef2").exists())

    def test_modification_sans_champ_mot_de_passe(self):
        utilisateur = creer_utilisateur("chef", service=self.service)
        response = self.client.get(
            reverse("administration:compte_update", args=[utilisateur.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("mot_de_passe", response.context["form"].fields)

        self.client.post(
            reverse("administration:compte_update", args=[utilisateur.pk]),
            {
                "nom_complet": "Nom Modifié",
                "username": "chef",
                "email": "",
                "role": User.Role.CHEF_SERVICE,
                "service": self.autre_service.pk,
                "is_active": "on",
            },
        )
        utilisateur.refresh_from_db()
        self.assertEqual(utilisateur.nom_complet, "Nom Modifié")
        self.assertEqual(utilisateur.service, self.autre_service)

    def test_auto_desactivation_interdite(self):
        response = self.client.post(
            reverse("administration:compte_update", args=[self.admin.pk]),
            {
                "nom_complet": self.admin.nom_complet,
                "username": self.admin.username,
                "email": "",
                "role": User.Role.ADMIN,
                "is_active": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Vous ne pouvez pas désactiver votre propre compte")
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_dernier_admin_actif_non_desactivable(self):
        # Le garde-fou est vérifié directement : dans l'interface, l'utilisateur
        # qui agit est lui-même un administrateur actif et compte donc toujours
        # parmi les autres administrateurs.
        from django.test import RequestFactory

        from administration.views import _blocage_desactivation_compte

        self.admin2.is_active = False
        self.admin2.save(update_fields=["is_active"])
        requete = RequestFactory().post("/")
        requete.user = self.admin2
        blocage = _blocage_desactivation_compte(requete, self.admin)
        self.assertEqual(
            blocage, "Impossible de désactiver le dernier administrateur actif."
        )
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_autre_admin_peut_etre_desactive(self):
        self.client.force_login(self.admin2)
        response = self.client.post(
            reverse("administration:compte_desactiver", args=[self.admin.pk])
        )
        self.assertRedirects(response, reverse("administration:comptes"))
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_active)
        self.admin2.refresh_from_db()
        self.assertTrue(self.admin2.is_active)

    def test_desactivation_par_formulaire_journalisee_comme_telle(self):
        self.client.force_login(self.admin2)
        response = self.client.post(
            reverse("administration:compte_update", args=[self.admin.pk]),
            {
                "nom_complet": self.admin.nom_complet,
                "username": self.admin.username,
                "email": "",
                "role": User.Role.ADMIN,
                "is_active": "",
            },
        )
        self.assertRedirects(response, reverse("administration:comptes"))
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_active)
        entrees = AuditLog.objects.filter(entite="utilisateur", entite_id=str(self.admin.pk))
        self.assertEqual(entrees.filter(action="desactivation").count(), 1)
        self.assertEqual(entrees.filter(action="modification").count(), 0)

    def test_reactivation_par_formulaire_journalisee_comme_telle(self):
        utilisateur = creer_utilisateur("chef", service=self.service)
        utilisateur.is_active = False
        utilisateur.save(update_fields=["is_active"])
        response = self.client.post(
            reverse("administration:compte_update", args=[utilisateur.pk]),
            {
                "nom_complet": utilisateur.nom_complet,
                "username": utilisateur.username,
                "email": "",
                "role": User.Role.CHEF_SERVICE,
                "service": self.service.pk,
                "is_active": "on",
            },
        )
        self.assertRedirects(response, reverse("administration:comptes"))
        utilisateur.refresh_from_db()
        self.assertTrue(utilisateur.is_active)
        entrees = AuditLog.objects.filter(
            entite="utilisateur", entite_id=str(utilisateur.pk)
        )
        self.assertEqual(entrees.filter(action="reactivation").count(), 1)
        self.assertEqual(entrees.filter(action="modification").count(), 0)

    def test_desactivation_puis_reactivation(self):
        utilisateur = creer_utilisateur("chef", service=self.service)

        response = self.client.get(
            reverse("administration:compte_desactiver", args=[utilisateur.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Désactiver ce compte ?")

        response = self.client.post(
            reverse("administration:compte_desactiver", args=[utilisateur.pk])
        )
        self.assertRedirects(response, reverse("administration:comptes"))
        utilisateur.refresh_from_db()
        self.assertFalse(utilisateur.is_active)
        self.assertTrue(
            AuditLog.objects.filter(
                action="desactivation", entite="utilisateur", entite_id=str(utilisateur.pk)
            ).exists()
        )

        response = self.client.post(
            reverse("administration:compte_reactiver", args=[utilisateur.pk])
        )
        self.assertRedirects(response, reverse("administration:comptes"))
        utilisateur.refresh_from_db()
        self.assertTrue(utilisateur.is_active)
        self.assertTrue(
            AuditLog.objects.filter(
                action="reactivation", entite="utilisateur", entite_id=str(utilisateur.pk)
            ).exists()
        )

    def test_reinitialisation_affiche_le_mot_de_passe_une_seule_fois(self):
        utilisateur = creer_utilisateur("chef", service=self.service)
        url = reverse("administration:compte_mot_de_passe", args=[utilisateur.pk])

        response = self.client.post(
            url,
            {
                "mot_de_passe": MOT_DE_PASSE_SOLIDE,
                "confirmation": MOT_DE_PASSE_SOLIDE,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, MOT_DE_PASSE_SOLIDE)
        self.assertContains(response, "il ne sera plus affiché")

        utilisateur.refresh_from_db()
        self.assertTrue(utilisateur.check_password(MOT_DE_PASSE_SOLIDE))

        entree = AuditLog.objects.get(
            action="reinitialisation_mot_de_passe", entite="utilisateur"
        )
        self.assertNotIn(MOT_DE_PASSE_SOLIDE, str(entree.avant))
        self.assertNotIn(MOT_DE_PASSE_SOLIDE, str(entree.apres))

        # Un simple rechargement de la page ne réaffiche pas le mot de passe.
        response = self.client.get(url)
        self.assertNotContains(response, MOT_DE_PASSE_SOLIDE)

    def test_filtres_de_la_liste_des_comptes(self):
        creer_utilisateur("chef_smo", service=self.service)
        creer_utilisateur("chef_scm", service=self.autre_service)
        creer_utilisateur("directeur", role=User.Role.DIRECTEUR)
        inactif = creer_utilisateur("ancien", service=self.service)
        inactif.is_active = False
        inactif.save(update_fields=["is_active"])

        response = self.client.get(reverse("administration:comptes"), {"role": "directeur"})
        self.assertEqual(
            [u.username for u in response.context["utilisateurs"]], ["directeur"]
        )

        response = self.client.get(
            reverse("administration:comptes"), {"service": self.autre_service.pk}
        )
        self.assertEqual([u.username for u in response.context["utilisateurs"]], ["chef_scm"])

        response = self.client.get(reverse("administration:comptes"), {"statut": "inactif"})
        self.assertEqual([u.username for u in response.context["utilisateurs"]], ["ancien"])

        response = self.client.get(reverse("administration:comptes"), {"q": "directeur"})
        self.assertEqual([u.username for u in response.context["utilisateurs"]], ["directeur"])

    def test_liste_des_comptes_ne_propose_pas_de_suppression(self):
        creer_utilisateur("chef", service=self.service)
        response = self.client.get(reverse("administration:comptes"))
        self.assertNotContains(response, "Supprimer le compte")
        self.assertNotContains(response, "supprimer/")


class StructureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.direction = Direction.objects.create(code="DGM", nom="Direction Générale")
        cls.service = Service.objects.create(
            direction=cls.direction, code="SMO", nom="Météorologie Opérationnelle"
        )
        cls.admin = creer_utilisateur("admin", role=User.Role.ADMIN)

    def setUp(self):
        self.client.force_login(self.admin)

    def test_tableau_structure_en_ecriture_simple(self):
        creer_utilisateur("chef", service=self.service)
        response = self.client.get(reverse("administration:structure"))
        self.assertContains(response, "etat-simple--actif")
        self.assertNotContains(response, "Chef actif")
        self.assertNotContains(response, "Désactivation bloquée")
        self.assertNotContains(response, "badge-soft")

    def test_creation_direction_normalise_le_code(self):
        response = self.client.post(
            reverse("administration:direction_create"),
            {"code": " dsm ", "nom": "Direction des Services Météorologiques", "actif": "on"},
        )
        self.assertRedirects(response, reverse("administration:structure"))
        direction = Direction.objects.get(code="DSM")
        self.assertEqual(direction.nom, "Direction des Services Météorologiques")
        self.assertTrue(
            AuditLog.objects.filter(
                action="creation", entite="direction", entite_id=str(direction.pk)
            ).exists()
        )

    def test_desactivation_direction_avec_service_actif_bloquee(self):
        response = self.client.post(
            reverse("administration:direction_desactiver", args=[self.direction.pk]),
            follow=True,
        )
        self.assertContains(response, "Impossible de désactiver")
        self.direction.refresh_from_db()
        self.assertTrue(self.direction.actif)

    def test_desactivation_direction_sans_service_actif(self):
        self.service.actif = False
        self.service.save(update_fields=["actif"])
        response = self.client.post(
            reverse("administration:direction_desactiver", args=[self.direction.pk])
        )
        self.assertRedirects(response, reverse("administration:structure"))
        self.direction.refresh_from_db()
        self.assertFalse(self.direction.actif)
        self.assertTrue(
            AuditLog.objects.filter(
                action="desactivation",
                entite="direction",
                entite_id=str(self.direction.pk),
            ).exists()
        )

    def test_reactivation_direction(self):
        self.direction.actif = False
        self.direction.save(update_fields=["actif"])
        response = self.client.post(
            reverse("administration:direction_reactiver", args=[self.direction.pk])
        )
        self.assertRedirects(response, reverse("administration:structure"))
        self.direction.refresh_from_db()
        self.assertTrue(self.direction.actif)

    def test_suppression_direction_avec_services_bloquee(self):
        response = self.client.post(
            reverse("administration:direction_supprimer", args=[self.direction.pk]),
            follow=True,
        )
        self.assertContains(response, "Impossible de supprimer")
        self.assertTrue(Direction.objects.filter(pk=self.direction.pk).exists())

    def test_suppression_direction_vide(self):
        direction = Direction.objects.create(code="VIDE", nom="Direction Vide")
        response = self.client.get(
            reverse("administration:direction_supprimer", args=[direction.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Supprimer cette direction ?")

        response = self.client.post(
            reverse("administration:direction_supprimer", args=[direction.pk])
        )
        self.assertRedirects(response, reverse("administration:structure"))
        self.assertFalse(Direction.objects.filter(pk=direction.pk).exists())
        self.assertTrue(
            AuditLog.objects.filter(
                action="suppression", entite="direction", entite_id=str(direction.pk)
            ).exists()
        )

    def test_desactivation_service_avec_chef_actif_bloquee(self):
        creer_utilisateur("chef", service=self.service)
        response = self.client.post(
            reverse("administration:service_desactiver", args=[self.service.pk]),
            follow=True,
        )
        self.assertContains(response, "Impossible de désactiver")
        self.service.refresh_from_db()
        self.assertTrue(self.service.actif)

    def test_desactivation_service_sans_chef_actif(self):
        response = self.client.post(
            reverse("administration:service_desactiver", args=[self.service.pk])
        )
        self.assertRedirects(response, reverse("administration:structure"))
        self.service.refresh_from_db()
        self.assertFalse(self.service.actif)

        response = self.client.post(
            reverse("administration:service_reactiver", args=[self.service.pk])
        )
        self.assertRedirects(response, reverse("administration:structure"))
        self.service.refresh_from_db()
        self.assertTrue(self.service.actif)

    def test_suppression_service_avec_dependances_bloquee(self):
        creer_utilisateur("chef", service=self.service)
        response = self.client.post(
            reverse("administration:service_supprimer", args=[self.service.pk]),
            follow=True,
        )
        self.assertContains(response, "Impossible de supprimer")
        self.assertTrue(Service.objects.filter(pk=self.service.pk).exists())

    def test_suppression_service_sans_dependance(self):
        service = Service.objects.create(
            direction=self.direction, code="LIBRE", nom="Service Libre"
        )
        response = self.client.post(
            reverse("administration:service_supprimer", args=[service.pk])
        )
        self.assertRedirects(response, reverse("administration:structure"))
        self.assertFalse(Service.objects.filter(pk=service.pk).exists())
        self.assertTrue(
            AuditLog.objects.filter(
                action="suppression", entite="service", entite_id=str(service.pk)
            ).exists()
        )

    def test_ajout_service_masque_pour_direction_inactive(self):
        self.service.actif = False
        self.service.save(update_fields=["actif"])
        self.direction.actif = False
        self.direction.save(update_fields=["actif"])

        response = self.client.get(reverse("administration:structure"))
        self.assertContains(response, "Réactivez la direction pour ajouter un service")
        self.assertNotContains(
            response, f"{reverse('administration:service_create')}?direction={self.direction.pk}"
        )

    def test_modification_direction_ne_contourne_pas_la_desactivation(self):
        response = self.client.post(
            reverse("administration:direction_update", args=[self.direction.pk]),
            {
                "code": self.direction.code,
                "nom": self.direction.nom,
                "actif": "",
            },
        )
        self.assertRedirects(response, reverse("administration:structure"))
        self.direction.refresh_from_db()
        self.assertTrue(self.direction.actif)
        self.assertNotIn("actif", self.client.get(
            reverse("administration:direction_update", args=[self.direction.pk])
        ).context["form"].fields)

    def test_modification_service_ne_contourne_pas_la_desactivation(self):
        creer_utilisateur("chef", service=self.service)
        response = self.client.post(
            reverse("administration:service_update", args=[self.service.pk]),
            {
                "direction": self.direction.pk,
                "code": self.service.code,
                "nom": self.service.nom,
                "actif": "",
            },
        )
        self.assertRedirects(response, reverse("administration:structure"))
        self.service.refresh_from_db()
        self.assertTrue(self.service.actif)
        self.assertNotIn("actif", self.client.get(
            reverse("administration:service_update", args=[self.service.pk])
        ).context["form"].fields)


class ExercicesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.direction = Direction.objects.create(code="DGM", nom="Direction Générale")
        cls.service = Service.objects.create(
            direction=cls.direction, code="SMO", nom="Météorologie Opérationnelle"
        )
        cls.admin = creer_utilisateur("admin", role=User.Role.ADMIN)

    def setUp(self):
        self.client.force_login(self.admin)

    def test_creation_exercice_courant(self):
        ancien = Exercice.objects.create(annee=2025, courant=True)
        response = self.client.post(
            reverse("administration:exercice_create"),
            {"annee": 2026, "courant": "on"},
        )
        self.assertRedirects(response, reverse("administration:exercices"))
        ancien.refresh_from_db()
        nouveau = Exercice.objects.get(annee=2026)
        self.assertTrue(nouveau.courant)
        self.assertFalse(ancien.courant)
        self.assertTrue(
            AuditLog.objects.filter(
                action="creation", entite="exercice", entite_id=str(nouveau.pk)
            ).exists()
        )

    def test_liste_exercices_ne_propose_pas_de_modification(self):
        exercice = Exercice.objects.create(annee=2025)
        response = self.client.get(reverse("administration:exercices"))
        self.assertContains(response, "Exercice 2025")
        self.assertNotContains(response, f"/administration/exercices/{exercice.pk}/modifier/")
        self.assertContains(response, "Nouvel exercice")

    def test_definir_exercice_courant(self):
        ancien = Exercice.objects.create(annee=2025, courant=True)
        nouveau = Exercice.objects.create(annee=2026)
        response = self.client.post(
            reverse("administration:exercice_courant", args=[nouveau.pk])
        )
        self.assertRedirects(response, reverse("administration:exercices"))
        ancien.refresh_from_db()
        nouveau.refresh_from_db()
        self.assertFalse(ancien.courant)
        self.assertTrue(nouveau.courant)
        self.assertTrue(
            AuditLog.objects.filter(
                action="changement_courant",
                entite="exercice",
                entite_id=str(nouveau.pk),
            ).exists()
        )

    def test_exercice_cloture_ne_peut_pas_devenir_courant(self):
        exercice = Exercice.objects.create(
            annee=2025, statut=Exercice.Statut.CLOTURE
        )
        response = self.client.post(
            reverse("administration:exercice_courant", args=[exercice.pk]), follow=True
        )
        self.assertContains(response, "ne peut pas devenir")
        exercice.refresh_from_db()
        self.assertFalse(exercice.courant)

    def test_cloture_exercice_non_courant(self):
        exercice = Exercice.objects.create(annee=2025)
        response = self.client.post(
            reverse("administration:exercice_cloturer", args=[exercice.pk])
        )
        self.assertRedirects(response, reverse("administration:exercices"))
        exercice.refresh_from_db()
        self.assertEqual(exercice.statut, Exercice.Statut.CLOTURE)
        self.assertIsNotNone(exercice.cloture_le)
        self.assertFalse(exercice.courant)
        self.assertTrue(
            AuditLog.objects.filter(
                action="cloture", entite="exercice", entite_id=str(exercice.pk)
            ).exists()
        )

    def test_cloture_exercice_courant_exige_un_choix(self):
        exercice = Exercice.objects.create(annee=2025, courant=True)
        response = self.client.post(
            reverse("administration:exercice_cloturer", args=[exercice.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choisissez un nouvel exercice courant")
        exercice.refresh_from_db()
        self.assertEqual(exercice.statut, Exercice.Statut.OUVERT)

    def test_cloture_exercice_courant_avec_nouveau_courant(self):
        exercice = Exercice.objects.create(annee=2025, courant=True)
        suivant = Exercice.objects.create(annee=2026)
        response = self.client.post(
            reverse("administration:exercice_cloturer", args=[exercice.pk]),
            {"nouveau_courant": suivant.pk},
        )
        self.assertRedirects(response, reverse("administration:exercices"))
        exercice.refresh_from_db()
        suivant.refresh_from_db()
        self.assertEqual(exercice.statut, Exercice.Statut.CLOTURE)
        self.assertFalse(exercice.courant)
        self.assertTrue(suivant.courant)

    def test_cloture_exercice_courant_sans_courant_apres_confirmation(self):
        exercice = Exercice.objects.create(annee=2025, courant=True)
        response = self.client.post(
            reverse("administration:exercice_cloturer", args=[exercice.pk]),
            {"confirmer_aucun": "on"},
        )
        self.assertRedirects(response, reverse("administration:exercices"))
        exercice.refresh_from_db()
        self.assertEqual(exercice.statut, Exercice.Statut.CLOTURE)
        self.assertFalse(Exercice.objects.filter(courant=True).exists())

    def test_reouverture_exercice(self):
        exercice = Exercice.objects.create(
            annee=2025,
            statut=Exercice.Statut.CLOTURE,
            cloture_le=timezone.now(),
        )
        response = self.client.post(
            reverse("administration:exercice_reouvrir", args=[exercice.pk])
        )
        self.assertRedirects(response, reverse("administration:exercices"))
        exercice.refresh_from_db()
        self.assertEqual(exercice.statut, Exercice.Statut.OUVERT)
        self.assertIsNone(exercice.cloture_le)
        self.assertTrue(
            AuditLog.objects.filter(
                action="reouverture", entite="exercice", entite_id=str(exercice.pk)
            ).exists()
        )

    def test_suppression_exercice_exige_l_annee(self):
        exercice = Exercice.objects.create(annee=2025)
        url = reverse("administration:exercice_supprimer", args=[exercice.pk])

        response = self.client.post(url, {"annee": 2024})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "saisie ne correspond pas")
        self.assertTrue(Exercice.objects.filter(pk=exercice.pk).exists())

        response = self.client.post(url, {"annee": 2025})
        self.assertRedirects(response, reverse("administration:exercices"))
        self.assertFalse(Exercice.objects.filter(pk=exercice.pk).exists())
        self.assertTrue(
            AuditLog.objects.filter(
                action="suppression", entite="exercice", entite_id=str(exercice.pk)
            ).exists()
        )

    def test_suppression_exercice_bloquee_par_un_import(self):
        exercice = Exercice.objects.create(annee=2025)
        ImportBatch.objects.create(
            service=self.service,
            exercice=exercice,
            fichier="imports/test.xlsx",
            mode=ImportBatch.Mode.CREATION,
            statut=ImportBatch.Statut.APPLIQUE,
            cree_par=self.admin,
        )
        url = reverse("administration:exercice_supprimer", args=[exercice.pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Suppression impossible")

        response = self.client.post(url, {"annee": 2025}, follow=True)
        self.assertContains(response, "Impossible de supprimer")
        self.assertTrue(Exercice.objects.filter(pk=exercice.pk).exists())


class JournalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = creer_utilisateur("admin", role=User.Role.ADMIN)
        cls.chef = creer_utilisateur("chef", nom_complet="Chef Service")

    def setUp(self):
        self.client.force_login(self.admin)

    def _entree(self, action="creation", entite="utilisateur", utilisateur=None, **extra):
        return AuditLog.objects.create(
            utilisateur=utilisateur or self.admin,
            action=action,
            entite=entite,
            entite_id=extra.pop("entite_id", "1"),
            avant=extra.pop("avant", None),
            apres=extra.pop("apres", None),
        )

    def test_filtres_action_entite_et_utilisateur(self):
        self._entree(action="creation", entite="utilisateur")
        self._entree(action="suppression", entite="direction")
        self._entree(action="creation", entite="service", utilisateur=self.chef)

        response = self.client.get(reverse("administration:journal"), {"action": "creation"})
        self.assertEqual(len(response.context["lignes"]), 2)

        response = self.client.get(reverse("administration:journal"), {"entite": "direction"})
        self.assertEqual(len(response.context["lignes"]), 1)

        response = self.client.get(
            reverse("administration:journal"), {"utilisateur": self.chef.pk}
        )
        self.assertEqual(len(response.context["lignes"]), 1)

    def test_filtre_par_periode(self):
        ancienne = self._entree(action="creation", entite="utilisateur")
        AuditLog.objects.filter(pk=ancienne.pk).update(
            horodatage=timezone.now() - timedelta(days=10)
        )
        recente = self._entree(action="suppression", entite="direction")

        aujourd_hui = timezone.localdate().isoformat()
        response = self.client.get(
            reverse("administration:journal"), {"debut": aujourd_hui}
        )
        self.assertEqual(
            [ligne["log"].pk for ligne in response.context["lignes"]], [recente.pk]
        )

        il_y_a_longtemps = (timezone.localdate() - timedelta(days=5)).isoformat()
        response = self.client.get(
            reverse("administration:journal"), {"fin": il_y_a_longtemps}
        )
        self.assertEqual(
            [ligne["log"].pk for ligne in response.context["lignes"]], [ancienne.pk]
        )

    def test_details_avant_apres_affiches(self):
        self._entree(
            action="modification",
            entite="utilisateur",
            avant={"nom_complet": "Ancien Nom"},
            apres={"nom_complet": "Nouveau Nom"},
        )
        response = self.client.get(reverse("administration:journal"))
        self.assertContains(response, "Voir le détail")
        self.assertContains(response, "Ancien Nom")
        self.assertContains(response, "Nouveau Nom")
        self.assertContains(response, "Nom complet")

    def test_detail_modification_masque_les_champs_inchanges(self):
        self._entree(
            action="modification",
            entite="utilisateur",
            avant={
                "nom_complet": "Nom inchangé",
                "email": "ancien@example.org",
            },
            apres={
                "nom_complet": "Nom inchangé",
                "email": "nouveau@example.org",
            },
        )
        response = self.client.get(reverse("administration:journal"))
        details = response.context["lignes"][0]["details"]
        champs = [detail["champ"] for detail in details]
        self.assertNotIn("Nom complet", champs)
        self.assertIn("Adresse email", champs)
        self.assertEqual(len(details), 1)
        self.assertContains(response, "Nom inchangé")

    def test_objet_activite_affiche_le_libelle_et_les_champs_modifies(self):
        direction = Direction.objects.create(code="DGM", nom="Direction Générale")
        service = Service.objects.create(
            direction=direction, code="SMO", nom="Météorologie Opérationnelle"
        )
        exercice = Exercice.objects.create(annee=2025, courant=True)
        objectif_global = ObjectifGlobal.objects.create(
            exercice=exercice,
            service=service,
            code="OG1",
            libelle="Objectif global",
        )
        objectif_specifique = ObjectifSpecifique.objects.create(
            objectif_global=objectif_global,
            code="OS1",
            libelle="Objectif spécifique",
        )
        activite = Activite.objects.create(
            objectif_specifique=objectif_specifique,
            libelle="Former les agents à la maintenance des stations",
            trimestre=2,
        )
        self._entree(
            action="modification",
            entite="activite",
            entite_id=str(activite.pk),
            avant={"statut": "En cours", "cible_annuelle": 100},
            apres={"statut": "Terminé", "cible_annuelle": 120},
        )
        response = self.client.get(reverse("administration:journal"))
        self.assertContains(
            response, "Former les agents à la maintenance des stations"
        )
        self.assertContains(response, "Statut")
        self.assertContains(response, "En cours")
        self.assertContains(response, "Terminé")
        self.assertContains(response, "Cible annuelle")
        self.assertContains(response, "100")
        self.assertContains(response, "120")
        self.assertNotContains(response, f"Activité #{activite.pk}")

    def test_detail_conserve_le_libelle_metier(self):
        cle = "Réalisé — Activité SMO — Indicateur SMO (T2)"
        self._entree(
            action="saisie",
            entite="realisation",
            entite_id="2025-T2",
            avant={cle: 1},
            apres={cle: 2},
        )
        response = self.client.get(reverse("administration:journal"))
        self.assertContains(response, cle)
        self.assertContains(response, "Suivi du T2 2025")

    def test_suivi_affiche_le_service_de_chaque_utilisateur(self):
        direction = Direction.objects.create(code="DGM2", nom="Direction Test")
        service = Service.objects.create(
            direction=direction, code="SMO2", nom="Service de saisie"
        )
        agent = creer_utilisateur("agent", service=service)
        self._entree(
            action="saisie",
            entite="realisation",
            entite_id="2025-T2",
            utilisateur=self.admin,
        )
        self._entree(
            action="saisie",
            entite="realisation",
            entite_id="2025-T2",
            utilisateur=agent,
        )
        response = self.client.get(reverse("administration:journal"))
        contextes = [ligne["contexte"] for ligne in response.context["lignes"]]
        self.assertIn("Service de saisie", contextes)
        self.assertIn("", contextes)

    def test_titre_utilise_le_libelle_stocke_dans_chaque_entree(self):
        for libelle in ("Premier nom", "Second nom"):
            self._entree(
                action="modification",
                entite="activite",
                entite_id="987654",
                avant={"libelle": libelle},
                apres={"libelle": libelle, "statut": "En cours"},
            )
        response = self.client.get(reverse("administration:journal"))
        objets = [ligne["objet"] for ligne in response.context["lignes"]]
        self.assertIn("Premier nom", objets)
        self.assertIn("Second nom", objets)
        self.assertContains(response, "Premier nom")
        self.assertContains(response, "Second nom")

    def test_detail_ne_montre_pas_les_codes_techniques(self):
        self._entree(
            action="saisie",
            entite="realisation",
            entite_id="2025-T2",
            avant={"Réalisation I1.1.1.1 — T2": 1},
            apres={"Réalisation I1.1.1.1 — T2": 2},
        )
        response = self.client.get(reverse("administration:journal"))
        self.assertNotContains(response, "I1.1.1.1")
        self.assertContains(response, "Réalisation — T2")

    def test_detail_creation_affiche_les_valeurs_enregistrees(self):
        self._entree(
            action="creation",
            entite="activite",
            apres={"libelle": "Nouvelle activité", "statut": "En cours"},
        )
        response = self.client.get(reverse("administration:journal"))
        self.assertContains(response, "journal-facture")
        self.assertContains(response, "Champ")
        self.assertContains(response, "Valeur")
        self.assertContains(response, "Nouvelle activité")
        self.assertContains(response, "En cours")
        self.assertNotContains(response, "Avant")

    def test_detail_suppression_informe_l_action_et_les_valeurs(self):
        self._entree(
            action="suppression",
            entite="activite",
            avant={"libelle": "Ancienne activité", "statut": "En cours"},
        )
        response = self.client.get(reverse("administration:journal"))
        self.assertContains(response, "Activité supprimée.")
        self.assertContains(response, "Ancienne activité")
        self.assertContains(response, "En cours")
        self.assertNotContains(response, "Valeurs supprimées")
        self.assertNotContains(response, "Après")

    def test_suppression_sans_valeurs_informe_simplement_l_action(self):
        self._entree(action="suppression", entite="activite")
        response = self.client.get(reverse("administration:journal"))
        self.assertContains(response, "Activité supprimée.")
        self.assertContains(response, "Voir le détail")

    def test_detail_statuts_activite_affiches_en_phrases(self):
        self._entree(
            action="saisie",
            entite="realisation",
            entite_id="2025-T2",
            apres={
                "statuts_activite": {
                    "Activité A": "En cours → Terminé",
                    "Activité B": "En cours → Terminé",
                }
            },
        )
        response = self.client.get(reverse("administration:journal"))
        self.assertContains(response, "Activité A : En cours → Terminé.")
        self.assertContains(response, "Activité B : En cours → Terminé.")
        self.assertNotContains(response, "Statuts d'activité")

    def test_saisie_affichee_en_phrases_de_changement(self):
        cle = "Réalisé — Activité SMO — Indicateur SMO (T2)"
        self._entree(
            action="saisie",
            entite="realisation",
            entite_id="2025-T2",
            avant={cle: 1},
            apres={cle: 2},
        )
        response = self.client.get(reverse("administration:journal"))
        self.assertContains(response, f"{cle} : 1 → 2.")

    def test_action_desactivation_affichee_en_phrase(self):
        self._entree(
            action="desactivation",
            entite="utilisateur",
            apres={"actif": "Non"},
        )
        response = self.client.get(reverse("administration:journal"))
        self.assertContains(response, "Le compte a été désactivé.")
        self.assertNotContains(response, "Actif")

    def test_detail_import_masque_les_compteurs_nuls_et_libelle_mode(self):
        self._entree(
            action="import",
            entite="plan",
            entite_id="SMO-2025",
            apres={
                "objectifs_globaux_crees": 0,
                "objectifs_globaux_mis_a_jour": 3,
                "activites_creees": 0,
                "activites_mises_a_jour": 6,
                "mode": "mise_a_jour",
            },
        )
        response = self.client.get(reverse("administration:journal"))
        champs = {
            detail["champ"]: detail
            for detail in response.context["lignes"][0]["details"]
        }
        self.assertNotIn("Objectifs globaux créés", champs)
        self.assertNotIn("Activités créées", champs)
        self.assertEqual(champs["Objectifs globaux mis à jour"]["apres"], "3")
        self.assertEqual(champs["Activités mises à jour"]["apres"], "6")
        self.assertEqual(champs["Mode"]["apres"], "Mise à jour")
        self.assertContains(
            response,
            "Import terminé en mode « Mise à jour » : "
            "3 objectifs globaux mis à jour et 6 activités mises à jour.",
        )
        self.assertNotContains(response, "mise_a_jour")

    def test_resume_import_respecte_les_accords(self):
        self._entree(
            action="import",
            entite="plan",
            entite_id="SMO-2025",
            apres={
                "objectifs_globaux_crees": 1,
                "activites_creees": 1,
                "mode": "creation",
            },
        )
        response = self.client.get(reverse("administration:journal"))
        self.assertContains(response, "1 objectif global créé")
        self.assertContains(response, "1 activité créée")

    def test_pagination_par_cinquante(self):
        for index in range(51):
            self._entree(entite_id=str(index))
        response = self.client.get(reverse("administration:journal"))
        self.assertEqual(len(response.context["lignes"]), 50)
        self.assertContains(response, "Page 1 sur 2")

        response = self.client.get(
            reverse("administration:journal"), {"page": 2, "action": "creation"}
        )
        self.assertEqual(len(response.context["lignes"]), 1)
        self.assertEqual(response.context["querystring"], "action=creation")

    def test_journal_reserve_a_l_admin(self):
        self.client.force_login(self.chef)
        self.assertEqual(
            self.client.get(reverse("administration:journal")).status_code, 403
        )


class ImportsAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.direction = Direction.objects.create(code="DGM", nom="Direction Générale")
        cls.service = Service.objects.create(
            direction=cls.direction, code="SMO", nom="Météorologie Opérationnelle"
        )
        cls.autre_service = Service.objects.create(
            direction=cls.direction, code="SCM", nom="Climatologie"
        )
        cls.exercice = Exercice.objects.create(annee=2025, courant=True)
        cls.autre_exercice = Exercice.objects.create(annee=2024)
        cls.admin = creer_utilisateur("admin", role=User.Role.ADMIN)
        cls.chef = creer_utilisateur("chef", service=cls.service)

    def setUp(self):
        self.client.force_login(self.admin)

    def _lot(self, service=None, exercice=None, mode=ImportBatch.Mode.CREATION, statut=ImportBatch.Statut.APPLIQUE):
        return ImportBatch.objects.create(
            service=service or self.service,
            exercice=exercice or self.exercice,
            fichier="imports/test.xlsx",
            mode=mode,
            statut=statut,
            cree_par=self.chef,
        )

    def test_historique_et_filtres(self):
        lot_smo = self._lot()
        lot_scm = self._lot(service=self.autre_service, exercice=self.autre_exercice)

        response = self.client.get(reverse("administration:imports"))
        self.assertEqual(len(response.context["page"].object_list), 2)
        self.assertContains(response, "Voir l'aperçu")

        response = self.client.get(
            reverse("administration:imports"), {"service": self.autre_service.pk}
        )
        self.assertEqual(
            [lot.pk for lot in response.context["page"].object_list], [lot_scm.pk]
        )

        response = self.client.get(
            reverse("administration:imports"), {"exercice": self.exercice.pk}
        )
        self.assertEqual(
            [lot.pk for lot in response.context["page"].object_list], [lot_smo.pk]
        )

        response = self.client.get(
            reverse("administration:imports"), {"mode": ImportBatch.Mode.CREATION}
        )
        self.assertEqual(len(response.context["page"].object_list), 2)

    def test_pagination_par_cinquante(self):
        for _ in range(51):
            self._lot()
        response = self.client.get(reverse("administration:imports"))
        self.assertEqual(len(response.context["page"].object_list), 50)
        self.assertContains(response, "Page 1 sur 2")

    def test_apercu_accessible_et_lecture_seule(self):
        lot = self._lot()
        response = self.client.get(reverse("import_apercu", args=[lot.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("import_appliquer", args=[lot.pk]))

    def test_telechargement_du_fichier(self):
        dossier = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, dossier, True)
        with override_settings(MEDIA_ROOT=dossier):
            lot = ImportBatch.objects.create(
                service=self.service,
                exercice=self.exercice,
                fichier=SimpleUploadedFile("plan.xlsx", b"contenu-excel"),
                mode=ImportBatch.Mode.CREATION,
                statut=ImportBatch.Statut.APPLIQUE,
                cree_par=self.chef,
            )
            response = self.client.get(
                reverse("administration:import_fichier", args=[lot.pk])
            )
            self.assertEqual(response.status_code, 200)
            self.assertIn("plan", response["Content-Disposition"])
            contenu = b"".join(response.streaming_content)
            self.assertEqual(contenu, b"contenu-excel")

    def test_telechargement_sans_fichier_renvoie_404(self):
        lot = ImportBatch.objects.create(
            service=self.service,
            exercice=self.exercice,
            fichier="",
            mode=ImportBatch.Mode.CREATION,
            statut=ImportBatch.Statut.APPLIQUE,
        )
        response = self.client.get(
            reverse("administration:import_fichier", args=[lot.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_imports_reserves_a_l_admin(self):
        self.client.force_login(self.chef)
        self.assertEqual(
            self.client.get(reverse("administration:imports")).status_code, 403
        )
