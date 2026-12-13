"""Vues de la cloche de notifications."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core.filtres import memoriser_filtre_ponctuel
from pta.models import Activite, NotificationLue
from pta.notifications import (
    CODES_ALERTE,
    entrees_non_lues,
    exercice_notifications,
)
from pta.statuts import statuts_effectifs


def _activite_visible(request, pk):
    """Récupère une activité en vérifiant le périmètre de l'utilisateur."""
    activite = get_object_or_404(
        Activite.objects.select_related(
            "objectif_specifique__objectif_global__service",
            "objectif_specifique__objectif_global__exercice",
        ),
        pk=pk,
    )
    if request.user.acces_global:
        return activite
    if (
        request.user.service_id is None
        or activite.objectif_specifique.objectif_global.service_id
        != request.user.service_id
    ):
        raise Http404
    return activite


def _filtre_activite(activite, statut):
    """Filtre ponctuel qui met l'activité cliquée en évidence."""
    return {
        "exercice": str(activite.exercice.pk),
        "trimestre": "tous",
        "statut": statut if statut in CODES_ALERTE else "",
        "q": activite.libelle,
        "direction": "",
        "service": "",
    }


@login_required
def notification_ouvrir(request, pk):
    """Marque une alerte comme lue puis ouvre le tableau de bord filtré.

    Le filtre est volontairement ponctuel : il n'est pas mémorisé et disparaît
    au rechargement, le tableau de bord retrouve alors ses filtres habituels.
    """
    activite = _activite_visible(request, pk)
    exercice = activite.exercice
    statut = statuts_effectifs([activite], exercice).get(
        activite.pk, activite.statut
    )

    if statut in CODES_ALERTE:
        NotificationLue.objects.get_or_create(
            utilisateur=request.user,
            activite=activite,
            statut=statut,
        )

    memoriser_filtre_ponctuel(request, _filtre_activite(activite, statut))
    return redirect("dashboard")


@login_required
def notification_voir_tout(request, code):
    """Ouvre le tableau de bord sur un groupe, sans mémoriser le filtre."""
    if code not in CODES_ALERTE:
        raise Http404

    exercice = exercice_notifications(request)
    if exercice is not None:
        memoriser_filtre_ponctuel(
            request,
            {
                "exercice": str(exercice.pk),
                "trimestre": "tous",
                "statut": code,
                "q": "",
                "direction": "",
                "service": "",
            },
        )
    return redirect("dashboard")


def _url_retour(request):
    suivant = request.POST.get("next") or request.META.get("HTTP_REFERER") or ""
    if suivant and url_has_allowed_host_and_scheme(
        suivant,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return suivant
    return reverse("dashboard")


@login_required
@require_POST
def notifications_marquer_tout_lu(request):
    """Marque comme lues toutes les alertes visibles de l'exercice courant."""
    exercice = exercice_notifications(request)
    if exercice is not None:
        entrees = entrees_non_lues(request.user, exercice)
        NotificationLue.objects.bulk_create(
            [
                NotificationLue(
                    utilisateur=request.user,
                    activite=activite,
                    statut=statut,
                )
                for activite, statut in entrees
            ],
            ignore_conflicts=True,
        )
        if entrees:
            messages.success(
                request, "Toutes les notifications ont été marquées comme lues."
            )
    return redirect(_url_retour(request))
