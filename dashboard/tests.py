"""Tests des calculs du tableau de bord."""

from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from organisation.models import Direction, Service
from pta.models import Activite, Budget, Exercice, Indicateur, ObjectifGlobal, ObjectifSpecifique
from suivi.models import Realisation

from .kpi import _cumuls, donnees_dashboard, mesure_activite, totaux_budget


class KpiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        direction = Direction.objects.create(code="DGM", nom="Direction Générale de la Météorologie")
        cls.service = Service.objects.create(direction=direction, code="SMO", nom="Météorologie Opérationnelle")
        cls.exercice = Exercice.objects.create(annee=2025, courant=True)
        cls.objectif = ObjectifGlobal.objects.create(
            exercice=cls.exercice, service=cls.service, code="OG1", libelle="Objectif global"
        )
        cls.objectif_specifique = ObjectifSpecifique.objects.create(
            objectif_global=cls.objectif, code="OS1.1", libelle="Objectif spécifique"
        )
        cls.activite = Activite.objects.create(
            objectif_specifique=cls.objectif_specifique,
            libelle="Activité",
            statut=Activite.Statut.EN_COURS,
        )
        cls.indicateur = Indicateur.objects.create(
            activite=cls.activite,
            code="I1.1.1.1",
            libelle="Indicateur",
            cible_annuelle=Decimal("100"),
        )

    def test_cibles_trimestrielles_par_defaut(self):
        self.assertEqual(self.indicateur.cible_pour_trimestre(1), Decimal("25.00"))
        self.assertEqual(self.indicateur.cible_pour_trimestre(2), Decimal("25.00"))
        self.assertEqual(self.indicateur.cible_cumulee(2), Decimal("50.00"))

    def test_cibles_explicites_et_vides(self):
        self.indicateur.cible_t1 = Decimal("10")
        self.indicateur.cible_t2 = None
        self.indicateur.cible_t3 = Decimal("30")
        self.indicateur.cible_t4 = Decimal("40")
        self.indicateur.save()
        self.assertEqual(self.indicateur.cible_pour_trimestre(1), Decimal("10"))
        self.assertEqual(self.indicateur.cible_pour_trimestre(2), Decimal("0.00"))
        self.assertEqual(self.indicateur.cible_cumulee(3), Decimal("40"))

    def test_taux_plafonne_a_100(self):
        Realisation.objects.create(indicateur=self.indicateur, trimestre=1, valeur=Decimal("150"))
        cumuls = _cumuls([self.indicateur], 1)
        mesure = mesure_activite(self.activite, cumuls)
        self.assertEqual(mesure["taux_realise"], Decimal("100.00"))

    def test_moyenne_des_indicateurs(self):
        deuxieme = Indicateur.objects.create(
            activite=self.activite,
            code="I1.1.1.2",
            libelle="Deuxième indicateur",
            cible_annuelle=Decimal("100"),
        )
        Realisation.objects.create(indicateur=self.indicateur, trimestre=1, valeur=Decimal("100"))
        Realisation.objects.create(indicateur=deuxieme, trimestre=1, valeur=Decimal("50"))
        cumuls = _cumuls([self.indicateur, deuxieme], 1)
        mesure = mesure_activite(self.activite, cumuls)
        self.assertEqual(mesure["taux_realise"], Decimal("75.00"))

    def test_mesure_sans_cible_trimestrielle(self):
        Realisation.objects.create(indicateur=self.indicateur, trimestre=1, valeur=Decimal("10"))
        cumuls = _cumuls([self.indicateur], 1)
        mesure = mesure_activite(self.activite, cumuls)
        self.assertNotIn("en_retard", mesure)
        self.assertNotIn("taux_cible", mesure)
        self.assertNotIn("ecart", mesure)

    def test_activite_sans_indicateur_non_mesurable(self):
        self.indicateur.delete()
        mesure = mesure_activite(self.activite, {})
        self.assertFalse(mesure["mesurable"])
        self.assertIsNone(mesure["taux_realise"])

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 2, 15))
    def test_kpi_globaux_avec_statut_effectif(self, _localdate):
        """Les KPI portent sur les activités du trimestre sélectionné."""
        self.activite.trimestre = 1
        self.activite.save(update_fields=["trimestre"])
        terminee = Activite.objects.create(
            objectif_specifique=self.objectif_specifique,
            libelle="Activité terminée",
            statut=Activite.Statut.TERMINE,
            trimestre=1,
        )
        indicateur_termine = Indicateur.objects.create(
            activite=terminee,
            code="I1.1.3.1",
            libelle="Indicateur terminé",
            cible_annuelle=Decimal("100"),
        )
        Realisation.objects.create(
            indicateur=indicateur_termine, trimestre=1, valeur=Decimal("100")
        )
        utilisateur = User.objects.create_user(
            username="directeur_test",
            password="directeur123",
            role=User.Role.DIRECTEUR,
        )

        donnees = donnees_dashboard(utilisateur, self.exercice, 1, {})

        self.assertEqual(donnees["total"], 2)
        self.assertEqual(donnees["affichees"], 2)
        self.assertEqual(donnees["compteurs"]["en_cours"], 1)
        self.assertEqual(donnees["compteurs"]["termine"], 1)
        self.assertEqual(donnees["compteurs"]["en_retard"], 0)
        self.assertEqual(donnees["compteurs"]["trop_tard"], 0)
        self.assertNotIn("priorites", donnees)
        # Moyenne globale : activité à 0 %, activité terminée à 100 %.
        self.assertEqual(donnees["avancement"], Decimal("50.00"))
        self.assertTrue(donnees["donut"].endswith("100.0000%"))

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_filtre_statut_en_retard_utilise_le_statut_effectif(self, _localdate):
        self.activite.trimestre = 2
        self.activite.save(update_fields=["trimestre"])
        terminee = Activite.objects.create(
            objectif_specifique=self.objectif_specifique,
            libelle="Activité terminée",
            statut=Activite.Statut.TERMINE,
            trimestre=1,
        )
        Indicateur.objects.create(
            activite=terminee,
            code="I1.1.3.2",
            libelle="Indicateur terminé",
            cible_annuelle=Decimal("100"),
        )
        utilisateur = User.objects.create_user(
            username="directeur_filtre",
            password="directeur123",
            role=User.Role.DIRECTEUR,
        )

        en_retard = donnees_dashboard(
            utilisateur, self.exercice, None, {"statut": "en_retard"}
        )
        self.assertEqual(en_retard["total"], 1)
        self.assertEqual(
            [ligne["activite"] for ligne in en_retard["lignes"]],
            [self.activite],
        )
        self.assertEqual(en_retard["compteurs"]["en_retard"], 1)

        en_cours = donnees_dashboard(
            utilisateur, self.exercice, None, {"statut": "en_cours"}
        )
        self.assertEqual(en_cours["total"], 0)
        self.assertEqual(en_cours["compteurs"]["en_cours"], 0)

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_filtre_statut_trop_tard(self, _localdate):
        self.activite.trimestre = 1
        self.activite.save(update_fields=["trimestre"])
        terminee = Activite.objects.create(
            objectif_specifique=self.objectif_specifique,
            libelle="Activité terminée",
            statut=Activite.Statut.TERMINE,
            trimestre=1,
        )
        Indicateur.objects.create(
            activite=terminee,
            code="I1.1.5.2",
            libelle="Indicateur terminé",
            cible_annuelle=Decimal("100"),
        )
        utilisateur = User.objects.create_user(
            username="directeur_trop_tard",
            password="directeur123",
            role=User.Role.DIRECTEUR,
        )

        trop_tard = donnees_dashboard(
            utilisateur, self.exercice, None, {"statut": "trop_tard"}
        )
        self.assertEqual(trop_tard["total"], 1)
        self.assertEqual(
            [ligne["activite"] for ligne in trop_tard["lignes"]],
            [self.activite],
        )
        self.assertEqual(trop_tard["compteurs"]["trop_tard"], 1)

    @patch("pta.statuts.timezone.localdate", return_value=date(2026, 2, 15))
    def test_tableau_de_bord_affiche_les_objectifs_sans_codes(self, _localdate):
        self.activite.trimestre = 1
        self.activite.save(update_fields=["trimestre"])
        utilisateur = User.objects.create_user(
            username="directeur_objectifs",
            password="directeur123",
            role=User.Role.DIRECTEUR,
        )
        self.client.force_login(utilisateur)

        response = self.client.get(reverse("dashboard"), {"trimestre": "tous"})

        self.assertContains(response, "Objectif global")
        self.assertContains(response, "Objectif spécifique")
        self.assertContains(response, self.objectif.libelle)
        self.assertContains(response, self.objectif_specifique.libelle)
        self.assertNotContains(response, self.objectif.code)
        self.assertNotContains(response, self.objectif_specifique.code)
        self.assertContains(response, "statut-texte--trop_tard")
        self.assertContains(response, "kpi-valeur--trop_tard")

    def test_dashboard_tous_les_trimestres(self):
        """Sans trimestre, toutes les activités et tous les cumuls sont pris."""
        self.activite.trimestre = 1
        self.activite.save(update_fields=["trimestre"])
        autre = Activite.objects.create(
            objectif_specifique=self.objectif_specifique,
            libelle="Activité du T3",
            trimestre=3,
        )
        indicateur = Indicateur.objects.create(
            activite=autre,
            code="I1.1.4.1",
            libelle="Indicateur du T3",
            cible_annuelle=Decimal("100"),
        )
        Realisation.objects.create(
            indicateur=self.indicateur, trimestre=4, valeur=Decimal("100")
        )
        Realisation.objects.create(
            indicateur=indicateur, trimestre=3, valeur=Decimal("50")
        )
        utilisateur = User.objects.create_user(
            username="directeur_tous",
            password="directeur123",
            role=User.Role.DIRECTEUR,
        )

        donnees = donnees_dashboard(utilisateur, self.exercice, None, {})

        self.assertEqual(donnees["total"], 2)
        self.assertEqual(
            {ligne["activite"] for ligne in donnees["lignes"]},
            {self.activite, autre},
        )
        # 100 % pour la première activité, 50 % pour la seconde.
        self.assertEqual(donnees["avancement"], Decimal("75.00"))
        self.assertTrue(donnees["donut"].endswith("100.0000%"))

    def test_dashboard_ne_garde_que_les_activites_du_trimestre(self):
        self.activite.trimestre = 1
        self.activite.save(update_fields=["trimestre"])
        autre = Activite.objects.create(
            objectif_specifique=self.objectif_specifique,
            libelle="Activité du T2",
            trimestre=2,
        )
        indicateur = Indicateur.objects.create(
            activite=autre,
            code="I1.1.2.1",
            libelle="Indicateur du T2",
            cible_annuelle=Decimal("100"),
        )
        Realisation.objects.create(
            indicateur=indicateur, trimestre=2, valeur=Decimal("50")
        )
        utilisateur = User.objects.create_user(
            username="directeur_trimestre",
            password="directeur123",
            role=User.Role.DIRECTEUR,
        )

        t1 = donnees_dashboard(utilisateur, self.exercice, 1, {})
        self.assertEqual(
            [ligne["activite"] for ligne in t1["lignes"]], [self.activite]
        )
        t2 = donnees_dashboard(utilisateur, self.exercice, 2, {})
        self.assertEqual([ligne["activite"] for ligne in t2["lignes"]], [autre])
        self.assertEqual(t2["avancement"], Decimal("50.00"))
        t3 = donnees_dashboard(utilisateur, self.exercice, 3, {})
        self.assertEqual(t3["total"], 0)
        self.assertIsNone(t3["avancement"])

    def test_budgets_jamais_additionnes_entre_devises(self):
        Budget.objects.create(
            activite=self.activite,
            montant_estime=Decimal("1000"),
            devise="USD",
            financement_ptf=Decimal("5000000"),
        )
        autre_activite = Activite.objects.create(
            objectif_specifique=self.objectif_specifique,
            libelle="Autre activité",
        )
        Budget.objects.create(
            activite=autre_activite,
            montant_estime=Decimal("2000"),
            devise="MGA",
            financement_etat=Decimal("2000"),
        )
        totaux = totaux_budget([self.activite, autre_activite])
        devises = {ligne["devise"]: ligne["montant"] for ligne in totaux["par_devise"]}
        self.assertEqual(devises["USD"], Decimal("1000.00"))
        self.assertEqual(devises["MGA"], Decimal("2000.00"))
        self.assertEqual(totaux["ptf"], Decimal("5000000.00"))
        self.assertEqual(totaux["etat"], Decimal("2000.00"))

    def test_activite_annulee_exclue_de_l_avancement_global(self):
        self.activite.trimestre = 1
        self.activite.save(update_fields=["trimestre"])
        Realisation.objects.create(
            indicateur=self.indicateur, trimestre=1, valeur=Decimal("100")
        )
        annulee = Activite.objects.create(
            objectif_specifique=self.objectif_specifique,
            libelle="Activité annulée",
            statut=Activite.Statut.ANNULE,
            trimestre=1,
        )
        indicateur_annule = Indicateur.objects.create(
            activite=annulee,
            code="I1.1.1.2",
            libelle="Indicateur annulé",
            cible_annuelle=Decimal("100"),
        )
        Realisation.objects.create(
            indicateur=indicateur_annule, trimestre=1, valeur=Decimal("0")
        )
        utilisateur = User.objects.create_user(
            username="directeur_annule",
            password="directeur123",
            role=User.Role.DIRECTEUR,
        )

        donnees = donnees_dashboard(utilisateur, self.exercice, 1, {})

        self.assertEqual(donnees["total"], 2)
        self.assertEqual(donnees["compteurs"]["annule"], 1)
        self.assertEqual(donnees["avancement"], Decimal("100.00"))

    def test_activite_annulee_exclue_des_totaux_budgetaires(self):
        Budget.objects.create(
            activite=self.activite,
            montant_estime=Decimal("1000"),
            devise="USD",
            financement_etat=Decimal("500"),
        )
        annulee = Activite.objects.create(
            objectif_specifique=self.objectif_specifique,
            libelle="Activité annulée",
            statut=Activite.Statut.ANNULE,
        )
        Budget.objects.create(
            activite=annulee,
            montant_estime=Decimal("2000"),
            devise="USD",
            financement_etat=Decimal("700"),
            financement_ptf=Decimal("300"),
        )

        totaux = totaux_budget([self.activite, annulee])
        devises = {ligne["devise"]: ligne["montant"] for ligne in totaux["par_devise"]}

        self.assertEqual(devises["USD"], Decimal("1000.00"))
        self.assertEqual(totaux["etat"], Decimal("500.00"))
        self.assertEqual(totaux["ptf"], Decimal("0.00"))
