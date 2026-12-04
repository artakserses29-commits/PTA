"""Tests de la saisie trimestrielle."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User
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
            objectif_specifique=cls.os_smo, code="A1.1.1", libelle="Activité SMO"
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
            objectif_specifique=cls.os_scm, code="A1.1.1", libelle="Activité SCM"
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
                f"commentaire_{self.indicateur_smo.pk}": "Saisie test",
            },
        )
        self.assertEqual(response.status_code, 302)
        realisation = Realisation.objects.get(indicateur=self.indicateur_smo, trimestre=2)
        self.assertEqual(realisation.valeur, Decimal("40"))
        self.assertEqual(realisation.modifie_par, self.chef_smo)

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
        response = self.client.get(reverse("suivi"))
        self.assertEqual(response.status_code, 200)
