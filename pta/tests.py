"""Tests des permissions et de la saisie du plan."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from organisation.models import Direction, Service
from pta.models import Activite, Exercice, Indicateur, ObjectifGlobal, ObjectifSpecifique


class PermissionsPlanTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        direction = Direction.objects.create(code="DGM", nom="Direction Générale de la Météorologie")
        cls.smo = Service.objects.create(direction=direction, code="SMO", nom="Météorologie Opérationnelle")
        cls.scm = Service.objects.create(direction=direction, code="SCM", nom="Climatologie et Modélisation")
        cls.exercice = Exercice.objects.create(annee=2025, courant=True)

        cls.chef_smo = User.objects.create_user(
            username="smo", password="smo123", role=User.Role.CHEF_SERVICE, service=cls.smo
        )
        cls.chef_scm = User.objects.create_user(
            username="scm", password="scm123", role=User.Role.CHEF_SERVICE, service=cls.scm
        )
        cls.directeur = User.objects.create_user(
            username="directeur", password="directeur123", role=User.Role.DIRECTEUR
        )
        cls.admin = User.objects.create_superuser(
            username="admin", password="admin123", role=User.Role.ADMIN
        )

        cls.og_smo = ObjectifGlobal.objects.create(
            exercice=cls.exercice, service=cls.smo, code="OG1", libelle="Objectif SMO"
        )
        cls.os_smo = ObjectifSpecifique.objects.create(
            objectif_global=cls.og_smo, code="OS1.1", libelle="OS SMO"
        )
        cls.activite_smo = Activite.objects.create(
            objectif_specifique=cls.os_smo, libelle="Activité SMO", trimestre=3
        )
        cls.indicateur_smo = Indicateur.objects.create(
            activite=cls.activite_smo,
            code="I1.1.1",
            libelle="Indicateur SMO",
            cible_annuelle=10,
        )
        cls.og_scm = ObjectifGlobal.objects.create(
            exercice=cls.exercice, service=cls.scm, code="OG1", libelle="Objectif SCM"
        )
        cls.os_scm = ObjectifSpecifique.objects.create(
            objectif_global=cls.og_scm, code="OS1.1", libelle="OS SCM"
        )
        cls.activite_scm = Activite.objects.create(
            objectif_specifique=cls.os_scm, libelle="Activité SCM"
        )

    def test_chef_ne_voit_que_son_service_dans_le_plan(self):
        self.client.force_login(self.chef_smo)
        response = self.client.get(reverse("plan"), {"service": self.scm.pk})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Activité SMO")
        self.assertNotContains(response, "Activité SCM")

    def test_chef_ne_peut_pas_modifier_une_activite_d_un_autre_service(self):
        self.client.force_login(self.chef_smo)
        response = self.client.get(reverse("activite_update", args=[self.activite_scm.pk]))
        self.assertEqual(response.status_code, 403)

    def test_directeur_lecture_seule(self):
        self.client.force_login(self.directeur)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("plan")).status_code, 200)
        self.assertEqual(
            self.client.get(reverse("activite_update", args=[self.activite_smo.pk])).status_code,
            403,
        )
        self.assertEqual(self.client.get(reverse("objectif_global_create")).status_code, 403)

    def test_directeur_voit_tous_les_services(self):
        self.client.force_login(self.directeur)
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Activité SMO")
        self.assertContains(response, "Activité SCM")

    def test_chef_voit_uniquement_son_service_dans_le_dashboard(self):
        self.client.force_login(self.chef_smo)
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Activité SMO")
        self.assertNotContains(response, "Activité SCM")

    def test_chef_cree_un_objectif_global(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("objectif_global_create"),
            {"code": "OG2", "libelle": "Nouvel objectif", "ordre": ""},
        )
        self.assertRedirects(response, reverse("plan"))
        self.assertTrue(
            ObjectifGlobal.objects.filter(
                exercice=self.exercice, service=self.smo, code="OG2"
            ).exists()
        )

    def test_code_objectif_global_en_doublon_refuse(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("objectif_global_create"),
            {"code": "OG1", "libelle": "Doublon", "ordre": ""},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "existe déjà")
        self.assertEqual(
            ObjectifGlobal.objects.filter(
                exercice=self.exercice, service=self.smo, code="OG1"
            ).count(),
            1,
        )

    def test_code_objectif_specifique_en_doublon_refuse(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            f"{reverse('objectif_specifique_create')}?global={self.og_smo.pk}",
            {"code": "OS1.1", "libelle": "Doublon", "ordre": ""},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "existe déjà")
        self.assertEqual(
            ObjectifSpecifique.objects.filter(
                objectif_global=self.og_smo, code="OS1.1"
            ).count(),
            1,
        )

    def test_code_indicateur_en_doublon_refuse(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("indicateur_create", args=[self.activite_smo.pk]),
            {
                "code": "I1.1.1",
                "libelle": "Doublon",
                "unite_mesure": "nombre",
                "cible_annuelle": "10",
                "ordre": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "existe déjà")
        self.assertEqual(
            Indicateur.objects.filter(
                activite=self.activite_smo, code="I1.1.1"
            ).count(),
            1,
        )

    def test_cloture_bloque_les_ecritures(self):
        self.exercice.statut = Exercice.Statut.CLOTURE
        self.exercice.save()
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("objectif_global_create"),
            {"code": "OG3", "libelle": "Interdit", "ordre": ""},
        )
        self.assertRedirects(response, reverse("plan"))
        self.assertFalse(
            ObjectifGlobal.objects.filter(
                exercice=self.exercice, service=self.smo, code="OG3"
            ).exists()
        )

    def test_chef_cree_une_activite_avec_prevision_et_cibles(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("activite_create"),
            {
                "objectif_specifique": self.os_smo.pk,
                "libelle": "Nouvelle activité",
                "description": "",
                "entites_impliquees": "DGM",
                "impact_socio_economique": "",
                "statut": Activite.Statut.EN_COURS,
                "trimestre": "4",
                "baseline": "12",
                "cible_annuelle": "30",
                "ordre": "",
            },
        )
        self.assertRedirects(response, reverse("plan"))
        activite = Activite.objects.get(libelle="Nouvelle activité")
        self.assertEqual(activite.statut, Activite.Statut.EN_COURS)
        self.assertEqual(activite.trimestre, 4)
        self.assertEqual(activite.baseline, 12)
        self.assertEqual(activite.cible_annuelle, 30)

    def test_chef_cree_une_activite_avec_indicateur(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("activite_create"),
            {
                "objectif_specifique": self.os_smo.pk,
                "libelle": "Activité avec indicateur",
                "description": "",
                "entites_impliquees": "DGM",
                "impact_socio_economique": "",
                "statut": Activite.Statut.EN_COURS,
                "trimestre": "2",
                "baseline": "23",
                "cible_annuelle": "30",
                "ordre": "",
                "indicateur_libelle": "Nombre de stations installées",
            },
        )
        self.assertRedirects(response, reverse("plan"))
        activite = Activite.objects.get(libelle="Activité avec indicateur")
        indicateur = activite.indicateurs.get()
        self.assertEqual(indicateur.libelle, "Nombre de stations installées")
        self.assertEqual(indicateur.code, "IND1")
        self.assertEqual(indicateur.baseline, "23")
        self.assertEqual(indicateur.cible_annuelle, Decimal("30"))

    def test_modification_activite_met_a_jour_l_indicateur(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("activite_update", args=[self.activite_smo.pk]),
            {
                "objectif_specifique": self.os_smo.pk,
                "libelle": self.activite_smo.libelle,
                "description": "",
                "entites_impliquees": "DGM",
                "impact_socio_economique": "",
                "statut": Activite.Statut.EN_COURS,
                "trimestre": "3",
                "baseline": "5",
                "cible_annuelle": "10",
                "ordre": "",
                "indicateur_libelle": "Indicateur mis à jour",
            },
        )
        self.assertRedirects(response, reverse("plan"))
        self.indicateur_smo.refresh_from_db()
        self.assertEqual(self.indicateur_smo.libelle, "Indicateur mis à jour")
        self.assertEqual(self.indicateur_smo.baseline, "5")
        self.assertEqual(self.indicateur_smo.cible_annuelle, Decimal("10"))

    def test_statuts_disponibles(self):
        self.assertEqual(
            list(Activite.Statut.values),
            [Activite.Statut.EN_COURS, Activite.Statut.TERMINE, Activite.Statut.ANNULE],
        )

    def test_filtre_trimestre_du_plan(self):
        og_hors_trimestre = ObjectifGlobal.objects.create(
            exercice=self.exercice,
            service=self.smo,
            code="OG2",
            libelle="Objectif hors trimestre",
        )
        os_hors_trimestre = ObjectifSpecifique.objects.create(
            objectif_global=og_hors_trimestre,
            code="OS2.1",
            libelle="OS hors trimestre",
        )
        Activite.objects.create(
            objectif_specifique=os_hors_trimestre,
            libelle="Activité hors trimestre",
        )

        self.client.force_login(self.chef_smo)
        response = self.client.get(reverse("plan"), {"trimestre": "3"})
        self.assertContains(response, "Activité SMO")
        self.assertContains(response, "Objectif SMO")
        self.assertNotContains(response, "Objectif hors trimestre")
        self.assertNotContains(response, "Activité hors trimestre")

        response = self.client.get(reverse("plan"), {"trimestre": "2"})
        self.assertNotContains(response, "Activité SMO")
        self.assertNotContains(response, "Objectif SMO")
        self.assertContains(response, "Aucune activité prévue pour le T2")
        self.assertContains(response, "Afficher toutes les activités")

    def test_aucune_mention_de_retard(self):
        self.client.force_login(self.chef_smo)
        for url in (reverse("dashboard"), reverse("plan")):
            response = self.client.get(url)
            self.assertNotContains(response, "En retard")
            self.assertNotContains(response, "en retard")
