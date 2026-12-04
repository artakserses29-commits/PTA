"""Tests des calculs du tableau de bord."""

from decimal import Decimal

from django.test import TestCase

from accounts.models import User
from organisation.models import Direction, Service
from pta.models import Activite, Budget, Exercice, Indicateur, ObjectifGlobal, ObjectifSpecifique
from suivi.models import Realisation

from .kpi import _cumuls, detail_activite, donnees_dashboard, mesure_activite, totaux_budget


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
            code="A1.1.1",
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
        mesure = mesure_activite(self.activite, 1, cumuls)
        self.assertEqual(mesure["taux_realise"], Decimal("100.00"))
        self.assertEqual(mesure["taux_cible"], Decimal("25.00"))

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
        mesure = mesure_activite(self.activite, 1, cumuls)
        self.assertEqual(mesure["taux_realise"], Decimal("75.00"))

    def test_retard_et_exclusion_des_activites_terminees(self):
        Realisation.objects.create(indicateur=self.indicateur, trimestre=1, valeur=Decimal("10"))
        cumuls = _cumuls([self.indicateur], 1)
        self.assertTrue(mesure_activite(self.activite, 1, cumuls)["en_retard"])
        self.activite.statut = Activite.Statut.TERMINE
        self.activite.save()
        self.assertFalse(mesure_activite(self.activite, 1, cumuls)["en_retard"])

    def test_activite_sans_indicateur_non_mesurable(self):
        self.indicateur.delete()
        mesure = mesure_activite(self.activite, 1, {})
        self.assertFalse(mesure["mesurable"])
        self.assertIsNone(mesure["taux_realise"])

    def test_detail_activite_expose_le_trimestre_courant(self):
        Realisation.objects.create(
            indicateur=self.indicateur, trimestre=2, valeur=Decimal("40")
        )
        data = detail_activite(self.activite, 2)
        ligne = data["indicateurs"][0]
        self.assertEqual(ligne["courant"]["trimestre"], 2)
        self.assertEqual(ligne["courant"]["valeur"], Decimal("40.00"))

    def test_filtre_retard_ne_fausse_pas_les_kpi_globaux(self):
        """Le filtre « en retard » ne réduit que le tableau, pas les KPI."""
        terminee = Activite.objects.create(
            objectif_specifique=self.objectif_specifique,
            code="A1.1.3",
            libelle="Activité terminée",
            statut=Activite.Statut.TERMINE,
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

        donnees = donnees_dashboard(
            utilisateur, self.exercice, 1, {"retard": "1"}
        )

        self.assertEqual(donnees["total"], 2)
        self.assertEqual(donnees["affichees"], 1)
        # Moyenne globale : activité en retard 0 %, activité terminée 100 %.
        self.assertEqual(donnees["avancement"], Decimal("50.00"))
        # 1 retard sur 1 activité mesurable non clôturée : la terminée est exclue.
        self.assertEqual(donnees["retard_pourcentage"], 100.0)
        self.assertTrue(donnees["donut"].endswith("100.0000%"))

    def test_budgets_jamais_additionnes_entre_devises(self):
        Budget.objects.create(
            activite=self.activite,
            montant_estime=Decimal("1000"),
            devise="USD",
            financement_ptf=Decimal("5000000"),
        )
        autre_activite = Activite.objects.create(
            objectif_specifique=self.objectif_specifique,
            code="A1.1.2",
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
