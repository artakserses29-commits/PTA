"""Vues transverses : sonde de santé, guide utilisateur et pages d'erreur."""

from django.contrib.auth.decorators import login_required
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render


def healthz(request):
    """Sonde utilisée par le serveur ou un outil de supervision."""
    try:
        with connection.cursor() as curseur:
            curseur.execute("SELECT 1")
    except Exception:
        return JsonResponse(
            {"statut": "erreur", "base_de_donnees": "indisponible"},
            status=503,
        )
    return JsonResponse({"statut": "ok", "base_de_donnees": "ok"})


@login_required
def guide(request):
    """Guide utilisateur consultable depuis l'application."""
    return render(request, "core/guide.html")
