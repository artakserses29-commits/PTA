from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from core.filtres import (
    memoriser_filtres,
    oublier_filtres,
    valeur_filtre,
)
from organisation.models import Direction, Service
from pta.models import Activite, Exercice

from .kpi import donnees_dashboard, detail_activite


def trimestre_courant():
    return (timezone.localdate().month - 1) // 3 + 1


def exercice_par_defaut():
    return Exercice.par_defaut()


def _trimestre_depuis_requete(request):
    try:
        trimestre = int(valeur_filtre(request, "trimestre", trimestre_courant()))
    except (TypeError, ValueError):
        trimestre = trimestre_courant()
    return min(max(trimestre, 1), 4)


def _entier(valeur, defaut=None):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return defaut


@login_required
def dashboard(request):
    if request.GET.get("reinitialiser") == "1":
        oublier_filtres(request)
        return redirect("dashboard")

    memoriser_filtres(request)

    exercice = exercice_par_defaut()
    if exercice is None:
        return render(request, "dashboard/sans_exercice.html")

    exercice_id = _entier(valeur_filtre(request, "exercice"))
    if exercice_id:
        exercice = Exercice.objects.filter(pk=exercice_id).first() or exercice

    trimestre = _trimestre_depuis_requete(request)
    filtres_dashboard = {
        "direction": valeur_filtre(request, "direction", "") or "",
        "service": valeur_filtre(request, "service", "") or "",
        "statut": valeur_filtre(request, "statut", "") or "",
        "q": valeur_filtre(request, "q", "") or "",
    }
    data = donnees_dashboard(request.user, exercice, trimestre, filtres_dashboard)

    services = Service.objects.filter(actif=True).select_related("direction").order_by("code")
    service_affiche = request.user.service
    if request.user.acces_global:
        service_affiche = None
        service_id = _entier(filtres_dashboard["service"])
        if service_id:
            service_affiche = services.filter(pk=service_id).first()

    context = {
        **data,
        "exercices": Exercice.objects.order_by("-annee"),
        "directions": Direction.objects.filter(actif=True).order_by("code"),
        "services": services,
        "statuts": Activite.Statut.choices,
        "trimestres": range(1, 5),
        "est_chef": request.user.est_chef_service,
        "est_directeur": request.user.est_directeur,
        "est_admin": request.user.est_admin,
        "filtres": filtres_dashboard,
        "service_affiche": service_affiche,
    }
    return render(request, "dashboard/dashboard.html", context)


@login_required
def activite_detail(request, pk):
    activite = get_object_or_404(
        Activite.objects.select_related(
            "objectif_specifique",
            "objectif_specifique__objectif_global",
            "objectif_specifique__objectif_global__service",
            "objectif_specifique__objectif_global__service__direction",
            "budget",
        ).prefetch_related("indicateurs__realisations"),
        pk=pk,
    )
    if not request.user.acces_global and activite.service != request.user.service:
        raise PermissionDenied

    trimestre = _trimestre_depuis_requete(request)
    data = detail_activite(activite, trimestre)
    return render(
        request,
        "dashboard/activite_detail.html",
        {
            **data,
            "exercice": activite.exercice,
            "trimestres": range(1, 5),
            "est_chef": request.user.est_chef_service,
        },
    )
