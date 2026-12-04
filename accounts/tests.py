"""Tests du compte utilisateur et du changement de mot de passe."""

from django.test import TestCase
from django.urls import reverse

from .models import User


class ChangerMotDePasseTests(TestCase):
    def setUp(self):
        self.utilisateur = User.objects.create_user(
            username="chef",
            password="motdepasse123",
            role=User.Role.CHEF_SERVICE,
        )

    def test_page_exige_une_connexion(self):
        response = self.client.get(reverse("password_change"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_page_accessible_apres_connexion(self):
        self.client.force_login(self.utilisateur)
        response = self.client.get(reverse("password_change"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Changer mon mot de passe")

    def test_changement_reussi_conserve_la_session(self):
        self.client.force_login(self.utilisateur)
        response = self.client.post(
            reverse("password_change"),
            {
                "old_password": "motdepasse123",
                "new_password1": "NouveauMotDePasse2026!",
                "new_password2": "NouveauMotDePasse2026!",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Votre mot de passe a été modifié")
        self.utilisateur.refresh_from_db()
        self.assertTrue(self.utilisateur.check_password("NouveauMotDePasse2026!"))
        # La session reste valide après le changement.
        self.assertEqual(self.client.get(reverse("guide")).status_code, 200)

    def test_ancien_mot_de_passe_incorrect_refuse(self):
        self.client.force_login(self.utilisateur)
        response = self.client.post(
            reverse("password_change"),
            {
                "old_password": "mauvais-mot-de-passe",
                "new_password1": "NouveauMotDePasse2026!",
                "new_password2": "NouveauMotDePasse2026!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.utilisateur.refresh_from_db()
        self.assertTrue(self.utilisateur.check_password("motdepasse123"))


class ConnexionTests(TestCase):
    def setUp(self):
        self.utilisateur = User.objects.create_user(
            username="chef",
            password="motdepasse123",
            role=User.Role.CHEF_SERVICE,
        )

    def test_utilisateur_connecte_redirige_vers_le_tableau_de_bord(self):
        self.client.force_login(self.utilisateur)
        response = self.client.get(reverse("login"))
        self.assertRedirects(response, reverse("dashboard"))
