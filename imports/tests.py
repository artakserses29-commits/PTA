"""Tests du parseur, de l'application et de l'export du canevas."""

from datetime import date
from decimal import Decimal
from io import BytesIO
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from openpyxl import Workbook

from accounts.models import User
from organisation.models import Direction, Service
from pta.models import Activite, Exercice, Indicateur, ObjectifGlobal

from .excel_export import exporter_consolide, exporter_service
from .models import ImportBatch
from .services import ImportErreur, appliquer, parse_canevas, resoudre_service


def construire_canevas(
    service_ligne="SERVICE : METEOROLOGIE OPERATIONNELLE (SMO)",
    budget_ligne_1="737 100 USD",
    cible_1=3,
    t1_1=None,
    cible_2=1,
):
    classeur = Workbook()
    ws = classeur.active
    ws.title = "PTA 2025"
    ws["A1"] = "PLAN DE TRAVAIL ANNUEL 2025"
    ws["A3"] = service_ligne
    entetes = {
        "A4": "OBJECTIF GLOBAL",
        "B4": "OBJECTIFS SPECIFIQUES",
        "C4": "ACTIVITES (1)",
        "D4": "ENTITES IMPLIQUEES (2)",
        "E4": "INDICATEURS (3)",
        "F4": "BASELINE (4)",
        "G4": "VALEURS CIBLES ANNUEL(5)",
        "H4": "T1 (6)",
        "I4": "T2 (7)",
        "J4": "T3 (8)",
        "K4": "T4 (9)",
        "L4": "BUDGET ESTIMATIF (10)",
        "M4": "ETAT",
        "N4": "PTF",
        "O4": "Autres",
        "P4": "IMPACTS SOCIO-ECONOMIQUES (12)",
    }
    for cellule, valeur in entetes.items():
        ws[cellule] = valeur

    ws["A6"] = "OBJECTIF GLOBAL 1 : Fournir une station météorologique par district"
    ws["B6"] = "OS1.1 : Renforcer les systèmes de surveillance"
    ws["C6"] = "Activité 1"
    ws["D6"] = "DGM"
    ws["E6"] = "Nombre de stations"
    ws["F6"] = "23"
    ws["G6"] = cible_1
    if t1_1 is not None:
        ws["H6"] = t1_1
    ws["L6"] = budget_ligne_1
    ws["N6"] = "3 464 370 000"
    ws["P6"] = "Impact 1"

    ws["C7"] = "Activité 2"
    ws["G7"] = cible_2
    ws["L7"] = "3 300 000 USD"
    ws["N7"] = "15 510 000 000"
    ws["P7"] = "Impact 2"

    ws.merge_cells("A6:A7")
    ws.merge_cells("B6:B7")
    ws.merge_cells("D6:D7")
    ws.merge_cells("E6:E7")

    flux = BytesIO()
    classeur.save(flux)
    flux.seek(0)
    return flux


class ImportCanevasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        direction = Direction.objects.create(code="DGM", nom="Direction Générale de la Météorologie")
        cls.service = Service.objects.create(direction=direction, code="SMO", nom="METEOROLOGIE OPERATIONNELLE")
        cls.exercice = Exercice.objects.create(annee=2025, courant=True)

    def test_parse_canevas_officiel(self):
        resultat = parse_canevas(construire_canevas())
        self.assertEqual(resultat.erreurs, [])
        self.assertEqual(resultat.annee, 2025)
        self.assertEqual(resultat.service_code, "SMO")
        self.assertEqual(len(resultat.lignes), 2)
        self.assertFalse(resultat.codes_techniques_presents)
        premiere = resultat.lignes[0]
        self.assertEqual(premiere.og_code, "OG1")
        self.assertEqual(premiere.os_code, "OS1.1")
        self.assertEqual(premiere.activite_libelle, "Activité 1")
        self.assertEqual(premiere.indicateur_code, "I1.1.1.1")
        self.assertEqual(premiere.budget_montant, Decimal("737100"))
        self.assertEqual(premiere.budget_devise, "USD")
        self.assertEqual(premiere.financement_ptf, Decimal("3464370000"))

    def test_application_creation(self):
        resultat = parse_canevas(construire_canevas())
        compteurs = appliquer(resultat, self.service, self.exercice, "creation")
        self.assertEqual(compteurs["objectifs_globaux_crees"], 1)
        self.assertEqual(compteurs["objectifs_specifiques_crees"], 1)
        self.assertEqual(compteurs["activites_creees"], 2)
        self.assertEqual(compteurs["indicateurs_crees"], 2)
        self.assertEqual(compteurs["budgets_enregistres"], 2)
        self.assertEqual(ObjectifGlobal.objects.count(), 1)
        self.assertEqual(Activite.objects.count(), 2)

    def test_activite_reprend_baseline_et_cible_du_premier_indicateur(self):
        resultat = parse_canevas(construire_canevas())
        appliquer(resultat, self.service, self.exercice, "creation")
        activite = Activite.objects.get(libelle="Activité 1")
        self.assertEqual(activite.baseline, 23)
        self.assertEqual(activite.cible_annuelle, 3)

    @patch("pta.statuts.timezone.localdate", return_value=date(2025, 5, 15))
    def test_export_colore_le_trimestre_sans_colonne_de_statut(self, _localdate):
        resultat = parse_canevas(construire_canevas())
        appliquer(resultat, self.service, self.exercice, "creation")
        activite_jaune = Activite.objects.get(libelle="Activité 1")
        activite_jaune.trimestre = 2
        activite_jaune.save(update_fields=["trimestre"])
        activite_rouge = Activite.objects.get(libelle="Activité 2")
        activite_rouge.trimestre = 1
        activite_rouge.save(update_fields=["trimestre"])
        terminee = Activite.objects.create(
            objectif_specifique=activite_jaune.objectif_specifique,
            libelle="Activité terminée",
            statut=Activite.Statut.TERMINE,
            trimestre=3,
        )
        annulee = Activite.objects.create(
            objectif_specifique=activite_jaune.objectif_specifique,
            libelle="Activité annulée",
            statut=Activite.Statut.ANNULE,
            trimestre=4,
        )

        classeur = exporter_service(self.service, self.exercice)
        pta = classeur[f"PTA {self.exercice.annee}"]

        def case_trimestre(libelle, trimestre):
            return next(
                ligne[7 + trimestre - 1]
                for ligne in pta.iter_rows(min_row=6)
                if ligne[2].value == libelle
            )

        # T2 encore rattrapable le 15 mai : case en jaune.
        self.assertTrue(
            case_trimestre("Activité 1", 2)
            .fill.fgColor.rgb.upper()
            .endswith("FFF2CC")
        )
        # T1 dépassé : case en rouge.
        self.assertTrue(
            case_trimestre("Activité 2", 1)
            .fill.fgColor.rgb.upper()
            .endswith("FCE4D6")
        )
        # Les activités terminée et annulée gardent leur trimestre marqué.
        for libelle, trimestre, couleur in (
            ("Activité terminée", terminee.trimestre, "E2EFDA"),
            ("Activité annulée", annulee.trimestre, "E7E6E6"),
        ):
            cellule = case_trimestre(libelle, trimestre)
            self.assertTrue(cellule.fill.fgColor.rgb.upper().endswith(couleur))

        suivi = classeur["Suivi"]
        entetes_suivi = [cellule.value for cellule in suivi[3]]
        self.assertNotIn("Statut", entetes_suivi)
        valeurs_suivi = [
            cellule.value
            for ligne in suivi.iter_rows(min_row=4)
            for cellule in ligne
            if cellule.value is not None
        ]
        self.assertNotIn("En retard", valeurs_suivi)
        self.assertNotIn("Trop tard", valeurs_suivi)

        consolide = exporter_consolide(self.exercice, [self.service])
        entetes_synthese = [cellule.value for cellule in consolide["Synthèse"][3]]
        self.assertNotIn("En retard", entetes_synthese)
        self.assertNotIn("Trop tard", entetes_synthese)

    def test_cibles_vides_donnent_25_pourcent(self):
        resultat = parse_canevas(construire_canevas())
        appliquer(resultat, self.service, self.exercice, "creation")
        indicateur = Indicateur.objects.get(code="I1.1.1.1")
        self.assertEqual(indicateur.cible_pour_trimestre(1), Decimal("0.75"))
        self.assertEqual(indicateur.cible_cumulee(4), Decimal("3.00"))

    def test_export_puis_reimport_sans_duplication(self):
        resultat = parse_canevas(construire_canevas())
        appliquer(resultat, self.service, self.exercice, "creation")
        classeur = exporter_service(self.service, self.exercice)
        flux = BytesIO()
        classeur.save(flux)
        flux.seek(0)
        reimport = parse_canevas(flux)
        self.assertEqual(reimport.erreurs, [])
        self.assertTrue(reimport.codes_techniques_presents)
        compteurs = appliquer(reimport, self.service, self.exercice, "mise_a_jour")
        self.assertEqual(compteurs["objectifs_globaux_crees"], 0)
        self.assertEqual(compteurs["activites_creees"], 0)
        self.assertEqual(compteurs["activites_mises_a_jour"], 2)
        self.assertEqual(ObjectifGlobal.objects.count(), 1)
        self.assertEqual(Activite.objects.count(), 2)

    def test_exercice_cloture_refuse_l_import(self):
        self.exercice.statut = Exercice.Statut.CLOTURE
        self.exercice.save()
        resultat = parse_canevas(construire_canevas())
        with self.assertRaises(ImportErreur):
            appliquer(resultat, self.service, self.exercice, "creation")
        self.assertEqual(ObjectifGlobal.objects.count(), 0)

    def test_service_inconnu(self):
        resultat = parse_canevas(
            construire_canevas(service_ligne="SERVICE : SERVICE INCONNU (XXX)")
        )
        self.assertEqual(resultat.service_code, "XXX")
        self.assertIsNone(resoudre_service(resultat))

    def test_budget_sans_devise_refuse(self):
        resultat = parse_canevas(construire_canevas(budget_ligne_1="1000"))
        self.assertTrue(
            any("devise absente" in erreur for erreur in resultat.erreurs)
        )

    def test_somme_t1_t4_differente_avertit(self):
        resultat = parse_canevas(construire_canevas(cible_1=100, t1_1=10))
        self.assertTrue(
            any("somme T1-T4" in avertissement for avertissement in resultat.avertissements)
        )

    def test_remplacement_supprime_et_recree_le_plan(self):
        resultat = parse_canevas(construire_canevas())
        appliquer(resultat, self.service, self.exercice, "creation")
        anciens_ids = set(Activite.objects.values_list("id", flat=True))

        compteurs = appliquer(resultat, self.service, self.exercice, "remplacement")

        self.assertEqual(compteurs["activites_creees"], 2)
        self.assertEqual(Activite.objects.count(), 2)
        nouveaux_ids = set(Activite.objects.values_list("id", flat=True))
        self.assertTrue(anciens_ids.isdisjoint(nouveaux_ids))

    def test_import_tout_ou_rien_si_erreur_bloquante(self):
        resultat = parse_canevas(construire_canevas(budget_ligne_1="1000"))
        self.assertTrue(resultat.erreurs)
        with self.assertRaises(ImportErreur):
            appliquer(resultat, self.service, self.exercice, "creation")
        self.assertEqual(ObjectifGlobal.objects.count(), 0)
        self.assertEqual(Activite.objects.count(), 0)

    def test_mode_creation_refuse_si_plan_existe(self):
        resultat = parse_canevas(construire_canevas())
        appliquer(resultat, self.service, self.exercice, "creation")
        resultat2 = parse_canevas(construire_canevas())
        with self.assertRaises(ImportErreur):
            appliquer(resultat2, self.service, self.exercice, "creation")


class PermissionsImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        direction = Direction.objects.create(code="DGM", nom="Direction Générale de la Météorologie")
        cls.service = Service.objects.create(direction=direction, code="SMO", nom="METEOROLOGIE OPERATIONNELLE")
        cls.exercice = Exercice.objects.create(annee=2025, courant=True)
        cls.chef = User.objects.create_user(
            username="smo",
            password="smo123",
            role=User.Role.CHEF_SERVICE,
            service=cls.service,
        )
        cls.admin = User.objects.create_superuser(
            username="admin",
            password="admin123",
            role=User.Role.ADMIN,
        )
        cls.lot = ImportBatch.objects.create(
            service=cls.service,
            exercice=cls.exercice,
            fichier="imports/test.xlsx",
            mode=ImportBatch.Mode.CREATION,
            statut=ImportBatch.Statut.ANALYSE,
            cree_par=cls.chef,
        )

    def test_admin_ne_peut_pas_annuler_un_import(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("import_annuler", args=[self.lot.pk]))
        self.assertEqual(response.status_code, 403)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.statut, ImportBatch.Statut.ANALYSE)

    def test_chef_peut_annuler_un_import_en_attente(self):
        self.client.force_login(self.chef)
        response = self.client.post(reverse("import_annuler", args=[self.lot.pk]))
        self.assertRedirects(
            response, reverse("import_apercu", args=[self.lot.pk])
        )
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.statut, ImportBatch.Statut.ANNULE)

    def test_export_sans_exercice_demande_le_choix(self):
        self.client.force_login(self.chef)
        response = self.client.get(reverse("export_canevas"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choisissez l'exercice à exporter")
        self.assertContains(
            response, f"{reverse('export_canevas')}?exercice={self.exercice.pk}"
        )

    def test_export_avec_exercice_renvoie_le_classeur(self):
        self.client.force_login(self.chef)
        response = self.client.get(
            reverse("export_canevas"), {"exercice": self.exercice.pk}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
