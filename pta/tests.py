"""Tests des permissions et de la saisie du plan."""

from datetime import date, datetime
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from organisation.models import Direction, Service
from pta.models import (
    Activite,
    Budget,
    Exercice,
    Indicateur,
    NotificationLue,
    ObjectifGlobal,
    ObjectifSpecifique,
)
from pta.notifications import notifications_utilisateur
from pta.statuts import EN_RETARD, TROP_TARD, statuts_effectifs, trimestre_reference
from suivi.models import Realisation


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
            objectif_specifique=cls.os_scm, libelle="Activité SCM", trimestre=3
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
        response = self.client.get(reverse("dashboard"), {"trimestre": 3})
        self.assertContains(response, "Activité SMO")
        self.assertContains(response, "Activité SCM")

    def test_chef_voit_uniquement_son_service_dans_le_dashboard(self):
        self.client.force_login(self.chef_smo)
        response = self.client.get(reverse("dashboard"), {"trimestre": 3})
        self.assertContains(response, "Activité SMO")
        self.assertNotContains(response, "Activité SCM")

    def test_dashboard_option_tous_affiche_tous_les_trimestres(self):
        self.client.force_login(self.chef_smo)
        response = self.client.get(reverse("dashboard"), {"trimestre": "tous"})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["trimestre"])
        self.assertContains(response, "Activité SMO")
        self.assertContains(response, 'value="tous"')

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

    def test_budget_du_plan_exclut_les_activites_annulees(self):
        Budget.objects.create(
            activite=self.activite_smo,
            montant_estime=Decimal("1000"),
            devise="MGA",
        )
        annulee = Activite.objects.create(
            objectif_specifique=self.os_smo,
            libelle="Activité annulée",
            statut=Activite.Statut.ANNULE,
        )
        Budget.objects.create(
            activite=annulee,
            montant_estime=Decimal("5000"),
            devise="MGA",
        )

        self.client.force_login(self.chef_smo)
        response = self.client.get(reverse("plan"))

        budgets = {
            ligne["devise"]: ligne["montant"]
            for ligne in response.context["plan_budgets"]
        }
        self.assertEqual(budgets["MGA"], Decimal("1000"))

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
        self.assertEqual(
            [objectif.code for objectif in response.context["objectifs"]],
            ["OG1"],
        )
        self.assertNotContains(response, "Objectif hors trimestre")
        self.assertNotContains(response, "Activité hors trimestre")

        response = self.client.get(reverse("plan"), {"trimestre": "2"})
        self.assertEqual(list(response.context["objectifs"]), [])
        self.assertContains(response, "Aucune activité prévue pour le T2")
        self.assertContains(response, "Afficher toutes les activités")

    @patch("pta.statuts.timezone.localdate", return_value=date(2026, 2, 15))
    def test_retard_affiche_sur_le_plan_et_le_dashboard(self, _localdate):
        self.client.force_login(self.chef_smo)
        plan = self.client.get(reverse("plan"))
        self.assertContains(plan, "Trop tard")
        self.assertContains(plan, "statut-texte--trop_tard")
        self.assertContains(plan, "statut-nombre--trop_tard")
        dashboard = self.client.get(reverse("dashboard"), {"trimestre": "tous"})
        self.assertContains(dashboard, "Trop tard")
        self.assertContains(dashboard, "statut-texte--trop_tard")


class StatutsEffectifsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        direction = Direction.objects.create(code="DGM2", nom="Direction Générale")
        cls.service = Service.objects.create(
            direction=direction, code="SMO2", nom="Service"
        )
        cls.exercice = Exercice.objects.create(annee=2025, courant=False)
        cls.objectif = ObjectifGlobal.objects.create(
            exercice=cls.exercice,
            service=cls.service,
            code="OG1",
            libelle="Objectif",
        )
        cls.objectif_specifique = ObjectifSpecifique.objects.create(
            objectif_global=cls.objectif, code="OS1.1", libelle="OS"
        )
        cls.activite = Activite.objects.create(
            objectif_specifique=cls.objectif_specifique,
            libelle="Activité",
            trimestre=2,
        )
        cls.indicateur = Indicateur.objects.create(
            activite=cls.activite,
            code="I1",
            libelle="Indicateur",
            cible_annuelle=Decimal("100"),
        )

    def statut(self, aujourd_hui, activite=None):
        activite = activite or self.activite
        return statuts_effectifs([activite], self.exercice, aujourd_hui)[activite.pk]

    def test_trimestre_reference_exercice_courant(self):
        self.assertEqual(trimestre_reference(self.exercice, date(2025, 2, 15)), 1)
        self.assertEqual(trimestre_reference(self.exercice, date(2025, 5, 15)), 2)
        self.assertEqual(trimestre_reference(self.exercice, date(2025, 11, 15)), 4)

    def test_trimestre_reference_exercice_passe_et_futur(self):
        self.assertEqual(trimestre_reference(self.exercice, date(2026, 2, 15)), 4)
        self.assertEqual(
            trimestre_reference(Exercice(annee=2027), date(2026, 2, 15)), 0
        )

    def test_trimestre_reference_exercice_cloture(self):
        self.exercice.statut = Exercice.Statut.CLOTURE
        self.exercice.cloture_le = timezone.make_aware(
            datetime(2025, 5, 10, 12, 0)
        )
        self.exercice.save()
        self.assertEqual(trimestre_reference(self.exercice, date(2026, 2, 15)), 2)

    def test_retard_quand_le_trimestre_est_depasse(self):
        self.assertEqual(self.statut(date(2025, 8, 15)), TROP_TARD)

    def test_retard_jaune_puis_rouge_a_j_moins_sept(self):
        Realisation.objects.create(
            indicateur=self.indicateur, trimestre=1, valeur=Decimal("10")
        )
        # T2 2025 se termine le 30 juin : jaune jusqu'au 22, rouge à partir du 23.
        self.assertEqual(self.statut(date(2025, 6, 22)), EN_RETARD)
        self.assertEqual(self.statut(date(2025, 6, 23)), TROP_TARD)
        self.assertEqual(self.statut(date(2025, 7, 1)), TROP_TARD)

    def test_pas_de_retard_avant_le_trimestre_prevu(self):
        self.activite.trimestre = 4
        self.activite.save(update_fields=["trimestre"])
        self.assertEqual(
            self.statut(date(2025, 5, 15)), Activite.Statut.EN_COURS
        )

    def test_retard_dans_le_trimestre_prevu_si_le_cumul_est_insuffisant(self):
        Realisation.objects.create(
            indicateur=self.indicateur, trimestre=1, valeur=Decimal("10")
        )
        self.assertEqual(self.statut(date(2025, 5, 15)), EN_RETARD)

    def test_pas_de_retard_si_le_cumul_atteint_le_seuil(self):
        Realisation.objects.create(
            indicateur=self.indicateur, trimestre=1, valeur=Decimal("25")
        )
        self.assertEqual(
            self.statut(date(2025, 5, 15)), Activite.Statut.EN_COURS
        )

    def test_rattrapage_pendant_le_trimestre(self):
        Realisation.objects.create(
            indicateur=self.indicateur, trimestre=1, valeur=Decimal("10")
        )
        Realisation.objects.create(
            indicateur=self.indicateur, trimestre=2, valeur=Decimal("15")
        )
        self.assertEqual(
            self.statut(date(2025, 5, 15)), Activite.Statut.EN_COURS
        )

    def test_activite_sans_trimestre_jamais_en_retard(self):
        self.activite.trimestre = None
        self.activite.save(update_fields=["trimestre"])
        self.assertEqual(
            self.statut(date(2026, 11, 15)), Activite.Statut.EN_COURS
        )

    def test_activite_terminee_ou_annulee_non_retardee(self):
        self.activite.statut = Activite.Statut.TERMINE
        self.activite.save(update_fields=["statut"])
        self.assertEqual(
            self.statut(date(2026, 11, 15)), Activite.Statut.TERMINE
        )
        self.activite.statut = Activite.Statut.ANNULE
        self.activite.save(update_fields=["statut"])
        self.assertEqual(
            self.statut(date(2026, 11, 15)), Activite.Statut.ANNULE
        )

    def test_exercice_passe_activite_t4_incomplete_trop_tard(self):
        self.activite.trimestre = 4
        self.activite.save(update_fields=["trimestre"])
        Realisation.objects.create(
            indicateur=self.indicateur, trimestre=1, valeur=Decimal("80")
        )
        self.assertEqual(self.statut(date(2026, 2, 15)), TROP_TARD)

    def test_exercice_passe_activite_t4_complete_non_retardee(self):
        self.activite.trimestre = 4
        self.activite.save(update_fields=["trimestre"])
        Realisation.objects.create(
            indicateur=self.indicateur, trimestre=1, valeur=Decimal("100")
        )
        self.assertEqual(
            self.statut(date(2026, 2, 15)), Activite.Statut.EN_COURS
        )

    def test_activite_non_mesurable_t4_exercice_passe_trop_tard(self):
        self.activite.trimestre = 4
        self.activite.save(update_fields=["trimestre"])
        self.indicateur.delete()
        self.assertEqual(self.statut(date(2026, 2, 15)), TROP_TARD)

    def test_activite_non_mesurable_trimestre_en_cours_non_retardee(self):
        self.indicateur.delete()
        self.assertEqual(
            self.statut(date(2025, 5, 15)), Activite.Statut.EN_COURS
        )


class NotificationsTests(TestCase):
    """Calcul et rendu de la cloche de notifications."""

    @classmethod
    def setUpTestData(cls):
        direction = Direction.objects.create(
            code="DGMN", nom="Direction des notifications"
        )
        cls.service_a = Service.objects.create(
            direction=direction, code="SMON", nom="Service A"
        )
        cls.service_b = Service.objects.create(
            direction=direction, code="SCMN", nom="Service B"
        )
        cls.exercice = Exercice.objects.create(annee=2025, courant=True)

        cls.chef_a = User.objects.create_user(
            username="chef_notifications_a",
            password="chef123",
            role=User.Role.CHEF_SERVICE,
            service=cls.service_a,
        )
        cls.directeur = User.objects.create_user(
            username="directeur_notifications",
            password="directeur123",
            role=User.Role.DIRECTEUR,
        )

        og_a = ObjectifGlobal.objects.create(
            exercice=cls.exercice,
            service=cls.service_a,
            code="OG1",
            libelle="Objectif A",
        )
        os_a = ObjectifSpecifique.objects.create(
            objectif_global=og_a, code="OS1.1", libelle="OS A"
        )
        og_b = ObjectifGlobal.objects.create(
            exercice=cls.exercice,
            service=cls.service_b,
            code="OG1",
            libelle="Objectif B",
        )
        os_b = ObjectifSpecifique.objects.create(
            objectif_global=og_b, code="OS1.1", libelle="OS B"
        )

        cls.activite_retard = Activite.objects.create(
            objectif_specifique=os_a,
            libelle="Activité en retard",
            trimestre=2,
        )
        Indicateur.objects.create(
            activite=cls.activite_retard,
            code="IA1",
            libelle="Indicateur retard",
            cible_annuelle=Decimal("100"),
        )
        cls.activite_trop_tard = Activite.objects.create(
            objectif_specifique=os_a,
            libelle="Activité trop tard",
            trimestre=1,
        )
        cls.activite_terminee = Activite.objects.create(
            objectif_specifique=os_a,
            libelle="Activité terminée",
            statut=Activite.Statut.TERMINE,
            trimestre=3,
        )
        Activite.objects.create(
            objectif_specifique=os_a,
            libelle="Activité annulée",
            statut=Activite.Statut.ANNULE,
            trimestre=1,
        )
        cls.activite_scm = Activite.objects.create(
            objectif_specifique=os_b,
            libelle="Activité SCM",
            trimestre=1,
        )
        activite_a_jour = Activite.objects.create(
            objectif_specifique=os_a,
            libelle="Activité à jour",
            trimestre=2,
        )
        indicateur_a_jour = Indicateur.objects.create(
            activite=activite_a_jour,
            code="IA2",
            libelle="Indicateur à jour",
            cible_annuelle=Decimal("100"),
        )
        Realisation.objects.create(
            indicateur=indicateur_a_jour,
            trimestre=1,
            valeur=Decimal("25"),
        )

    def libelles(self, donnees):
        return {
            item["libelle"]
            for groupe in donnees["groupes"]
            for item in groupe["activites"]
        }

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_chef_ne_voit_que_son_service(self, _localdate):
        donnees = notifications_utilisateur(self.chef_a, self.exercice)
        libelles = self.libelles(donnees)

        self.assertIn("Activité en retard", libelles)
        self.assertNotIn("Activité SCM", libelles)

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_directeur_voit_tous_les_services(self, _localdate):
        donnees = notifications_utilisateur(self.directeur, self.exercice)
        self.assertIn("Activité SCM", self.libelles(donnees))

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_groupes_et_badge(self, _localdate):
        donnees = notifications_utilisateur(self.chef_a, self.exercice)
        groupes = {groupe["code"]: groupe for groupe in donnees["groupes"]}

        self.assertEqual(groupes[TROP_TARD]["nombre"], 1)
        self.assertEqual(groupes[EN_RETARD]["nombre"], 1)
        self.assertEqual(groupes[Activite.Statut.TERMINE]["nombre"], 1)
        self.assertEqual(donnees["badge"], 3)
        self.assertEqual(donnees["total"], 3)
        self.assertEqual(donnees["badge_affiche"], "3")
        self.assertNotIn(Activite.Statut.ANNULE, groupes)

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_annulee_et_activite_a_jour_exclues(self, _localdate):
        libelles = self.libelles(
            notifications_utilisateur(self.chef_a, self.exercice)
        )
        self.assertNotIn("Activité annulée", libelles)
        self.assertNotIn("Activité à jour", libelles)

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_limite_par_groupe(self, _localdate):
        for index in range(7):
            activite = Activite.objects.create(
                objectif_specifique=self.activite_retard.objectif_specifique,
                libelle=f"Activité en retard {index}",
                trimestre=2,
            )
            Indicateur.objects.create(
                activite=activite,
                code=f"IL{index}",
                libelle="Indicateur",
                cible_annuelle=Decimal("100"),
            )

        donnees = notifications_utilisateur(self.chef_a, self.exercice, limite=5)
        groupe = next(
            groupe
            for groupe in donnees["groupes"]
            if groupe["code"] == EN_RETARD
        )

        self.assertEqual(len(groupe["activites"]), 5)
        self.assertGreater(groupe["nombre"], 5)

        self.client.force_login(self.chef_a)
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Voir tout")

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_cloche_rendue_dans_la_barre(self, _localdate):
        self.client.force_login(self.chef_a)
        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, "menu-notifications")
        self.assertContains(response, "notification-badge")
        self.assertContains(response, "Notifications : 3 alertes")
        self.assertContains(response, "Activité en retard")
        self.assertContains(response, "Activité terminée")
        self.assertContains(
            response,
            reverse("notification_ouvrir", args=[self.activite_retard.pk]),
        )
        self.assertContains(response, "Marquer tout comme lu")
        self.assertNotContains(response, "Ouvrir le tableau de bord")

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_clic_marque_lu_et_filtre_ponctuel(self, _localdate):
        self.client.force_login(self.chef_a)
        response = self.client.get(
            reverse("notification_ouvrir", args=[self.activite_retard.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("dashboard"))
        self.assertTrue(
            NotificationLue.objects.filter(
                utilisateur=self.chef_a,
                activite=self.activite_retard,
                statut=EN_RETARD,
            ).exists()
        )

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.context["filtres"]["statut"], EN_RETARD)
        self.assertEqual(
            response.context["filtres"]["q"], "Activité en retard"
        )
        self.assertEqual(response.context["filtres"]["direction"], "")
        self.assertEqual(response.context["filtres"]["service"], "")
        self.assertNotIn(
            "statut", self.client.session.get("filtres_consultation", {})
        )

        # Au rechargement, le filtre ponctuel a disparu.
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.context["filtres"]["statut"], "")
        self.assertEqual(response.context["filtres"]["q"], "")

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_lecture_terminee_persiste_apres_reconnexion(self, _localdate):
        self.client.force_login(self.chef_a)
        self.client.get(
            reverse("notification_ouvrir", args=[self.activite_terminee.pk])
        )
        self.client.logout()
        self.client.force_login(self.chef_a)

        donnees = notifications_utilisateur(self.chef_a, self.exercice)
        self.assertNotIn("Activité terminée", self.libelles(donnees))
        self.assertEqual(donnees["badge"], 2)

        nouvelle = Activite.objects.create(
            objectif_specifique=self.activite_terminee.objectif_specifique,
            libelle="Nouvelle activité terminée",
            statut=Activite.Statut.TERMINE,
            trimestre=4,
        )
        donnees = notifications_utilisateur(self.chef_a, self.exercice)
        groupe = next(
            groupe
            for groupe in donnees["groupes"]
            if groupe["code"] == Activite.Statut.TERMINE
        )
        self.assertEqual(groupe["nombre"], 1)
        self.assertEqual(groupe["activites"][0]["pk"], nouvelle.pk)
        self.assertEqual(donnees["badge"], 3)

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_escalade_de_statut_reapparait(self, _localdate):
        self.client.force_login(self.chef_a)
        self.client.get(
            reverse("notification_ouvrir", args=[self.activite_retard.pk])
        )

        self.activite_retard.trimestre = 1
        self.activite_retard.save(update_fields=["trimestre"])

        donnees = notifications_utilisateur(self.chef_a, self.exercice)
        self.assertIn("Activité en retard", self.libelles(donnees))
        groupe = next(
            groupe
            for groupe in donnees["groupes"]
            if groupe["code"] == TROP_TARD
        )
        self.assertEqual(groupe["nombre"], 2)
        self.assertEqual(donnees["badge"], 3)

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_marquer_tout_comme_lu(self, _localdate):
        self.client.force_login(self.chef_a)
        response = self.client.post(
            reverse("notifications_marquer_tout_lu"), {"next": "/plan/"}
        )

        self.assertRedirects(response, "/plan/")
        self.assertEqual(
            NotificationLue.objects.filter(utilisateur=self.chef_a).count(), 3
        )

        donnees = notifications_utilisateur(self.chef_a, self.exercice)
        self.assertEqual(donnees["badge"], 0)
        self.assertEqual(donnees["total"], 0)

        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Aucune notification non lue")
        self.assertNotContains(response, "Marquer tout comme lu")

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_nouvelle_activite_terminee_apres_tout_lu(self, _localdate):
        self.client.force_login(self.chef_a)
        self.client.post(reverse("notifications_marquer_tout_lu"))

        nouvelle = Activite.objects.create(
            objectif_specifique=self.activite_terminee.objectif_specifique,
            libelle="Activité terminée après tout lu",
            statut=Activite.Statut.TERMINE,
            trimestre=4,
        )

        donnees = notifications_utilisateur(self.chef_a, self.exercice)
        groupe = next(
            groupe
            for groupe in donnees["groupes"]
            if groupe["code"] == Activite.Statut.TERMINE
        )
        self.assertEqual(groupe["nombre"], 1)
        self.assertEqual(groupe["activites"][0]["pk"], nouvelle.pk)
        self.assertEqual(donnees["badge"], 1)

    def test_marquer_tout_comme_lu_refuse_get(self):
        self.client.force_login(self.chef_a)
        response = self.client.get(reverse("notifications_marquer_tout_lu"))
        self.assertEqual(response.status_code, 405)

    def test_clic_activite_autre_service_refuse(self):
        self.client.force_login(self.chef_a)
        response = self.client.get(
            reverse("notification_ouvrir", args=[self.activite_scm.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            NotificationLue.objects.filter(
                utilisateur=self.chef_a,
                activite=self.activite_scm,
            ).exists()
        )

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_voir_tout_filtre_ponctuel(self, _localdate):
        self.client.force_login(self.chef_a)
        response = self.client.get(
            reverse("notification_voir_tout", args=[EN_RETARD])
        )
        self.assertEqual(response.status_code, 302)

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.context["filtres"]["statut"], EN_RETARD)

        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.context["filtres"]["statut"], "")

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_exercice_suivi_depuis_les_filtres(self, _localdate):
        autre_exercice = Exercice.objects.create(annee=2024, courant=False)
        objectif = ObjectifGlobal.objects.create(
            exercice=autre_exercice,
            service=self.service_a,
            code="OG1",
            libelle="Objectif 2024",
        )
        objectif_specifique = ObjectifSpecifique.objects.create(
            objectif_global=objectif, code="OS1.1", libelle="OS 2024"
        )
        Activite.objects.create(
            objectif_specifique=objectif_specifique,
            libelle="Activité 2024",
            trimestre=1,
        )

        self.client.force_login(self.chef_a)
        session = self.client.session
        session["filtres_consultation"] = {"exercice": str(autre_exercice.pk)}
        session.save()

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(
            response.context["notifications"]["exercice"], autre_exercice
        )

    def test_exercice_invalide_dans_les_filtres_est_ignore(self):
        self.client.force_login(self.chef_a)
        session = self.client.session
        session["filtres_consultation"] = {"exercice": "tous"}
        session.save()

        response = self.client.get(reverse("dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["notifications"]["exercice"], self.exercice
        )

    def test_anonyme_sans_cloche(self):
        response = self.client.get(reverse("login"))
        self.assertNotContains(response, '<details class="menu-notifications">')
