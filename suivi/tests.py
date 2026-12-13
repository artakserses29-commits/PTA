"""Tests de la saisie trimestrielle."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from core.models import AuditLog
from organisation.models import Direction, Service
from pta.models import Activite, Exercice, Indicateur, ObjectifGlobal, ObjectifSpecifique
from suivi.models import Realisation


class SuiviTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        direction = Direction.objects.create(code="DGM", nom="Direction Générale de la Météorologie")
        cls.smo = Service.objects.create(direction=direction, code="SMO", nom="Météorologie Opérationnelle")
        cls.scm = Service.objects.create(direction=direction, code="SCM", nom="Climatologie et Modélisation")
        cls.exercice = Exercice.objects.create(annee=2025, courant=True)

        cls.chef_smo = User.objects.create_user(
            username="smo", password="smo123", role=User.Role.CHEF_SERVICE, service=cls.smo
        )
        cls.directeur = User.objects.create_user(
            username="directeur", password="directeur123", role=User.Role.DIRECTEUR
        )

        cls.og_smo = ObjectifGlobal.objects.create(
            exercice=cls.exercice, service=cls.smo, code="OG1", libelle="Objectif SMO"
        )
        cls.os_smo = ObjectifSpecifique.objects.create(
            objectif_global=cls.og_smo, code="OS1.1", libelle="OS SMO"
        )
        cls.activite_smo = Activite.objects.create(
            objectif_specifique=cls.os_smo, libelle="Activité SMO", trimestre=2
        )
        cls.indicateur_smo = Indicateur.objects.create(
            activite=cls.activite_smo, code="I1.1.1.1", libelle="Indicateur SMO", cible_annuelle=Decimal("100")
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
        cls.indicateur_scm = Indicateur.objects.create(
            activite=cls.activite_scm, code="I1.1.1.1", libelle="Indicateur SCM", cible_annuelle=Decimal("100")
        )

    def test_chef_enregistre_une_realisation(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "40",
            },
        )
        self.assertEqual(response.status_code, 302)
        realisation = Realisation.objects.get(indicateur=self.indicateur_smo, trimestre=2)
        self.assertEqual(realisation.valeur, Decimal("40"))
        self.assertEqual(realisation.modifie_par, self.chef_smo)

    def test_journal_enregistre_la_valeur_avant_et_apres(self):
        Realisation.objects.create(
            indicateur=self.indicateur_smo,
            trimestre=2,
            valeur=Decimal("1"),
            modifie_par=self.chef_smo,
        )
        self.client.force_login(self.chef_smo)
        self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "2",
            },
        )
        entree = AuditLog.objects.get(action="saisie", entite="realisation")
        cle = "Réalisé — Activité SMO — Indicateur SMO (T2)"
        self.assertEqual(entree.avant[cle], 1)
        self.assertEqual(entree.apres[cle], 2)

    def test_redirection_conserve_le_filtre_activite(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                "activite": self.activite_smo.pk,
                f"valeur_{self.indicateur_smo.pk}": "10",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(f"activite={self.activite_smo.pk}", response.url)

    def test_vider_une_valeur_efface_la_realisation(self):
        Realisation.objects.create(
            indicateur=self.indicateur_smo, trimestre=2, valeur=Decimal("40")
        )
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(
            Realisation.objects.filter(
                indicateur=self.indicateur_smo, trimestre=2
            ).exists()
        )

    def test_chef_ne_peut_pas_saisir_pour_un_autre_service(self):
        self.client.force_login(self.chef_smo)
        self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_scm.pk}": "40",
            },
        )
        self.assertFalse(Realisation.objects.filter(indicateur=self.indicateur_scm).exists())

    def test_directeur_ne_peut_pas_saisir(self):
        self.client.force_login(self.directeur)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "40",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Realisation.objects.filter(indicateur=self.indicateur_smo).exists())

    def test_cloture_bloque_la_saisie(self):
        self.exercice.statut = Exercice.Statut.CLOTURE
        self.exercice.save()
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "40",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Realisation.objects.filter(indicateur=self.indicateur_smo).exists())

    def test_directeur_consulte_le_suivi(self):
        self.client.force_login(self.directeur)
        response = self.client.get(reverse("suivi"), {"trimestre": 2})
        self.assertEqual(response.status_code, 200)

    def test_suivi_calcule_baseline_actualisee_et_reste(self):
        self.indicateur_smo.baseline = "23"
        self.indicateur_smo.cible_annuelle = Decimal("100")
        self.indicateur_smo.save()
        Realisation.objects.create(
            indicateur=self.indicateur_smo, trimestre=1, valeur=Decimal("1")
        )
        Realisation.objects.create(
            indicateur=self.indicateur_smo, trimestre=2, valeur=Decimal("2")
        )

        self.client.force_login(self.chef_smo)
        response = self.client.get(reverse("suivi"), {"trimestre": 2})
        self.assertEqual(response.status_code, 200)
        ligne = next(
            ligne
            for ligne in response.context["lignes"]
            if ligne["activite"] == self.activite_smo
        )
        item = next(
            item
            for item in ligne["indicateurs"]
            if item["indicateur"] == self.indicateur_smo
        )
        self.assertEqual(item["cumul"], Decimal("3"))
        self.assertEqual(item["baseline_actuelle"], Decimal("26"))
        self.assertEqual(item["reste"], Decimal("97"))

    def test_filtre_trimestre_affiche_uniquement_les_activites_prevues(self):
        Activite.objects.create(
            objectif_specifique=self.os_smo,
            libelle="Activité prévue au T3",
            trimestre=3,
        )
        self.client.force_login(self.chef_smo)

        reponse_t2 = self.client.get(reverse("suivi"), {"trimestre": 2})
        libelles_t2 = [
            ligne["activite"].libelle for ligne in reponse_t2.context["lignes"]
        ]
        self.assertIn("Activité SMO", libelles_t2)
        self.assertNotIn("Activité prévue au T3", libelles_t2)

        reponse_t3 = self.client.get(reverse("suivi"), {"trimestre": 3})
        libelles_t3 = [
            ligne["activite"].libelle for ligne in reponse_t3.context["lignes"]
        ]
        self.assertIn("Activité prévue au T3", libelles_t3)
        self.assertNotIn("Activité SMO", libelles_t3)

    def test_activite_sans_trimestre_absente_du_suivi(self):
        Activite.objects.create(
            objectif_specifique=self.os_smo,
            libelle="Activité sans trimestre",
        )
        self.client.force_login(self.chef_smo)
        response = self.client.get(reverse("suivi"), {"trimestre": 2})
        libelles = [
            ligne["activite"].libelle for ligne in response.context["lignes"]
        ]
        self.assertNotIn("Activité sans trimestre", libelles)

    def test_suivi_affiche_le_bouton_modifier_et_la_modale(self):
        self.client.force_login(self.chef_smo)
        response = self.client.get(reverse("suivi"), {"trimestre": 2})
        self.assertContains(response, "Modifier")
        self.assertContains(
            response, f'data-ouvrir-modale="modale-{self.activite_smo.pk}"'
        )
        self.assertContains(
            response, f'name="valeur_{self.indicateur_smo.pk}"'
        )
        self.assertContains(response, "Reste")
        self.assertContains(response, 'step="1"')
        self.assertContains(
            response, f'name="cible_{self.indicateur_smo.pk}"'
        )
        self.assertContains(response, 'max="100"')
        self.assertNotContains(
            response, f'name="commentaire_{self.indicateur_smo.pk}"'
        )
        self.assertNotContains(response, "Le trimestre choisi cumule")
        self.assertNotContains(response, "Prévu au T")
        self.assertNotContains(response, "Réalisé T")
        self.assertNotContains(response, "Cumul à T")
        self.assertNotContains(response, "— T4")
        self.assertNotContains(
            response, "Le réalisé ne peut pas dépasser la cible annuelle."
        )
        self.assertNotContains(response, 'class="actions-page"')

    def test_modification_cible_annuelle_synchronise_activite(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "3",
                f"cible_{self.indicateur_smo.pk}": "10",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.indicateur_smo.refresh_from_db()
        self.activite_smo.refresh_from_db()
        self.assertEqual(self.indicateur_smo.cible_annuelle, Decimal("10"))
        self.assertEqual(self.activite_smo.cible_annuelle, 10)
        self.assertEqual(
            Realisation.objects.get(
                indicateur=self.indicateur_smo, trimestre=2
            ).valeur,
            Decimal("3"),
        )

    def test_realise_superieur_a_la_cible_refuse(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "101",
            },
            follow=True,
        )
        self.assertContains(response, "ne peut pas dépasser")
        self.assertFalse(
            Realisation.objects.filter(
                indicateur=self.indicateur_smo, trimestre=2
            ).exists()
        )

    def test_cible_annuelle_decimale_refusee(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "1",
                f"cible_{self.indicateur_smo.pk}": "2.5",
            },
            follow=True,
        )
        self.assertContains(response, "cible annuelle doit être un nombre entier")
        self.assertFalse(
            Realisation.objects.filter(
                indicateur=self.indicateur_smo, trimestre=2
            ).exists()
        )

    def test_saisie_cumulee_ajuste_le_trimestre(self):
        Realisation.objects.create(
            indicateur=self.indicateur_smo, trimestre=1, valeur=Decimal("2")
        )
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "5",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Realisation.objects.get(
                indicateur=self.indicateur_smo, trimestre=2
            ).valeur,
            Decimal("3"),
        )

    def test_saisie_cumulee_refuse_un_nombre_decimal(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "3.5",
            },
            follow=True,
        )
        self.assertContains(response, "nombre entier")
        self.assertFalse(
            Realisation.objects.filter(
                indicateur=self.indicateur_smo, trimestre=2
            ).exists()
        )

    def test_saisie_cumulee_inferieure_au_precedent_ajuste_les_trimestres(self):
        Realisation.objects.create(
            indicateur=self.indicateur_smo, trimestre=1, valeur=Decimal("4")
        )
        Realisation.objects.create(
            indicateur=self.indicateur_smo, trimestre=2, valeur=Decimal("2")
        )
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 3,
                f"valeur_{self.indicateur_smo.pk}": "3",
            },
        )
        self.assertEqual(response.status_code, 302)
        valeurs = {
            realisation.trimestre: realisation.valeur
            for realisation in Realisation.objects.filter(
                indicateur=self.indicateur_smo
            )
        }
        self.assertEqual(
            valeurs,
            {1: Decimal("3"), 2: Decimal("0"), 3: Decimal("0")},
        )

    def test_saisie_cumulee_a_zero_efface_les_trimestres_precedents(self):
        Realisation.objects.create(
            indicateur=self.indicateur_smo, trimestre=1, valeur=Decimal("4")
        )
        Realisation.objects.create(
            indicateur=self.indicateur_smo, trimestre=2, valeur=Decimal("2")
        )
        self.activite_smo.statut = Activite.Statut.TERMINE
        self.activite_smo.save()
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 3,
                f"valeur_{self.indicateur_smo.pk}": "0",
            },
        )
        self.assertEqual(response.status_code, 302)
        valeurs = {
            realisation.trimestre: realisation.valeur
            for realisation in Realisation.objects.filter(
                indicateur=self.indicateur_smo
            )
        }
        self.assertEqual(
            valeurs,
            {1: Decimal("0"), 2: Decimal("0"), 3: Decimal("0")},
        )
        self.activite_smo.refresh_from_db()
        self.assertEqual(self.activite_smo.statut, Activite.Statut.EN_COURS)

    def test_reste_zero_passe_le_statut_a_termine(self):
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "10",
                f"cible_{self.indicateur_smo.pk}": "10",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.activite_smo.refresh_from_db()
        self.assertEqual(self.activite_smo.statut, Activite.Statut.TERMINE)

    def test_cible_superieure_au_realise_repasse_le_statut_en_cours(self):
        self.indicateur_smo.cible_annuelle = Decimal("10")
        self.indicateur_smo.save()
        Realisation.objects.create(
            indicateur=self.indicateur_smo, trimestre=1, valeur=Decimal("10")
        )
        self.activite_smo.statut = Activite.Statut.TERMINE
        self.activite_smo.save()
        self.client.force_login(self.chef_smo)
        response = self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "10",
                f"cible_{self.indicateur_smo.pk}": "20",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.activite_smo.refresh_from_db()
        self.assertEqual(self.activite_smo.statut, Activite.Statut.EN_COURS)

    def test_statut_annule_conserve_malgre_le_reste_zero(self):
        self.indicateur_smo.cible_annuelle = Decimal("10")
        self.indicateur_smo.save()
        self.activite_smo.statut = Activite.Statut.ANNULE
        self.activite_smo.save()
        self.client.force_login(self.chef_smo)
        self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "10",
            },
        )
        self.activite_smo.refresh_from_db()
        self.assertEqual(self.activite_smo.statut, Activite.Statut.ANNULE)

    def test_statut_termine_seulement_si_tous_les_indicateurs_sont_complets(self):
        autre = Indicateur.objects.create(
            activite=self.activite_smo,
            code="I1.1.1.2",
            libelle="Autre indicateur",
            cible_annuelle=Decimal("5"),
        )
        self.client.force_login(self.chef_smo)
        self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{self.indicateur_smo.pk}": "10",
                f"cible_{self.indicateur_smo.pk}": "10",
                f"valeur_{autre.pk}": "2",
            },
        )
        self.activite_smo.refresh_from_db()
        self.assertEqual(self.activite_smo.statut, Activite.Statut.EN_COURS)

        self.client.post(
            reverse("suivi_enregistrer"),
            {
                "exercice": self.exercice.pk,
                "trimestre": 2,
                f"valeur_{autre.pk}": "5",
            },
        )
        self.activite_smo.refresh_from_db()
        self.assertEqual(self.activite_smo.statut, Activite.Statut.TERMINE)

    def test_directeur_ne_voit_pas_le_bouton_modifier(self):
        self.client.force_login(self.directeur)
        response = self.client.get(reverse("suivi"), {"trimestre": 2})
        self.assertNotContains(response, "data-ouvrir-modale=")
