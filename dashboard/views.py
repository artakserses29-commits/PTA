from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from core.filtres import (
    consommer_filtre_ponctuel,
    memoriser_filtres,
    oublier_filtres,
    valeur_filtre,
)
from organisation.models import Direction, Service
from pta.models import Exercice
from pta.statuts import STATUTS_EFFECTIFS

from .kpi import donnees_dashboard


def trimestre_courant():
    return (timezone.localdate().month - 1) // 3 + 1


def exercice_par_defaut():
    return Exercice.par_defaut()


def _trimestre_depuis_valeur(valeur):
    if valeur in (None, "", "tous", "0"):
        return None
    try:
        trimestre = int(valeur)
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
    filtre_ponctuel = consommer_filtre_ponctuel(request)

    def valeur(champ, defaut=None):
        if champ in filtre_ponctuel:
            return filtre_ponctuel[champ]
        return valeur_filtre(request, champ, defaut)

    exercice = exercice_par_defaut()
    if exercice is None:
        return render(request, "dashboard/sans_exercice.html")

    exercice_id = _entier(valeur("exercice"))
    if exercice_id:
        exercice = Exercice.objects.filter(pk=exercice_id).first() or exercice

    trimestre = _trimestre_depuis_valeur(valeur("trimestre", trimestre_courant()))
    filtres_dashboard = {
        "direction": valeur("direction", "") or "",
        "service": valeur("service", "") or "",
        "statut": valeur("statut", "") or "",
        "q": valeur("q", "") or "",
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
        "statuts": STATUTS_EFFECTIFS,
        "trimestres": range(1, 5),
        "est_chef": request.user.est_chef_service,
        "est_directeur": request.user.est_directeur,
        "est_admin": request.user.est_admin,
        "filtres": filtres_dashboard,
        "service_affiche": service_affiche,
    }
    return render(request, "dashboard/dashboard.html", context)
