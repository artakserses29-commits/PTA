"""Vues des comptes : changement de mot de passe."""

from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy


class ChangerMotDePasseView(SuccessMessageMixin, PasswordChangeView):
    """Permet à chaque utilisateur connecté de changer son mot de passe."""

    template_name = "registration/password_change.html"
    success_url = reverse_lazy("dashboard")
    success_message = "Votre mot de passe a été modifié."
