"""Tests des vues transverses."""

from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class VuesTransversesTests(TestCase):
    def test_healthz_repond_ok(self):
        response = self.client.get(reverse("healthz"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["statut"], "ok")

    def test_guide_exige_une_connexion(self):
        response = self.client.get(reverse("guide"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_feuilles_de_style_versionnees(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "css/app.css?v=")
        self.assertContains(response, "css/registre.css?v=")

    def test_guide_accessible_apres_connexion(self):
        utilisateur = User.objects.create_user(
            username="chef", password="chef123", role=User.Role.CHEF_SERVICE
        )
        self.client.force_login(utilisateur)
        response = self.client.get(reverse("guide"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Guide utilisateur")
