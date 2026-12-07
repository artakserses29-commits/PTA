"""Saisie et consultation du suivi trimestriel."""

from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from core.filtres import (
    memoriser_filtres,
    oublier_filtres,
    valeur_filtre,
)
from core.models import AuditLog
from dashboard.kpi import detail_activite
from organisation.models import Service
from pta.models import Activite, Exercice, Indicateur
from suivi.models import Realisation


def trimestre_courant():
    return (timezone.localdate().month - 1) // 3 + 1


def exercice_courant():
    return Exercice.par_defaut()


def _entier(valeur, defaut=None):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return defaut


def _decimal(valeur):
    texte = str(valeur).replace("\u00a0", "").replace(" ", "").replace(",", ".")
    return Decimal(texte)


def _url_suivi(exercice, trimestre, activite=None):
    url = f"{reverse('suivi')}?exercice={exercice.pk}&trimestre={trimestre}"
    if activite:
        url += f"&activite={activite}"
    return url


@login_required
def suivi(request):
    if request.GET.get("reinitialiser") == "1":
        oublier_filtres(request)
        return redirect("suivi")

    memoriser_filtres(request)

    exercice = exercice_courant()
    exercice_id = _entier(valeur_filtre(request, "exercice"), None)
    if exercice_id:
        exercice = Exercice.objects.filter(pk=exercice_id).first() or exercice
    if exercice is None:
        return render(request, "dashboard/sans_exercice.html")

    trimestre = min(
        max(_entier(valeur_filtre(request, "trimestre"), trimestre_courant()), 1),
        4,
    )

    if request.user.est_chef_service:
        service = request.user.service
    else:
        services = Service.objects.filter(actif=True).select_related("direction").order_by("code")
        service_id = _entier(valeur_filtre(request, "service"), None)
        service = services.filter(pk=service_id).first() if service_id else services.first()
    if service is None:
        messages.warning(request, "Aucun service actif n'est disponible.")
        return render(request, "dashboard/sans_exercice.html")

    activites = (
        Activite.objects.filter(
            objectif_specifique__objectif_global__exercice=exercice,
            objectif_specifique__objectif_global__service=service,
        )
        .select_related(
            "objectif_specifique",
            "objectif_specifique__objectif_global",
            "budget",
        )
        .prefetch_related("indicateurs__realisations")
        .order_by(
            "objectif_specifique__objectif_global__ordre",
            "objectif_specifique__ordre",
            "ordre",
            "libelle",
        )
    )
    activite_id = _entier(request.GET.get("activite"), None)
    if activite_id:
        activites = activites.filter(pk=activite_id)

    lignes = []
    for activite in activites:
        detail = detail_activite(activite, trimestre)
        for ligne in detail["indicateurs"]:
            courant = next(
                (t for t in ligne["trimestres"] if t["trimestre"] == trimestre),
                {"valeur": None, "cible": Decimal("0")},
            )
            precedent = sum(
                (t["valeur"] or Decimal("0") for t in ligne["trimestres"] if t["trimestre"] < trimestre),
                Decimal("0"),
            )
            ligne["courant"] = courant
            ligne["precedent"] = precedent
        lignes.append(detail)

    peut_saisir = (
        request.user.est_chef_service
        and service == request.user.service
        and not exercice.est_cloture
    )
    context = {
        "exercice": exercice,
        "exercices": Exercice.objects.order_by("-annee"),
        "trimestre": trimestre,
        "trimestres": range(1, 5),
        "service": service,
        "services": Service.objects.filter(actif=True).select_related("direction").order_by("code"),
        "lignes": lignes,
        "peut_saisir": peut_saisir,
        "est_chef": request.user.est_chef_service,
        "activite_filtree": activite_id,
    }
    return render(request, "suivi/suivi.html", context)


@login_required
def suivi_enregistrer(request):
    if request.method != "POST":
        return redirect("suivi")
    if not request.user.est_chef_service:
        raise PermissionDenied("Seul le chef de service peut saisir les réalisations.")

    exercice = get_object_or_404(
        Exercice, pk=_entier(request.POST.get("exercice"))
    )
    if exercice.est_cloture:
        messages.error(request, f"L'exercice {exercice.annee} est clôturé : la saisie est impossible.")
        return redirect(f"{reverse('suivi')}?exercice={exercice.pk}")

    service = request.user.service
    if service is None:
        raise PermissionDenied("Aucun service n'est rattaché à votre compte.")

    trimestre = min(max(_entier(request.POST.get("trimestre"), trimestre_courant()), 1), 4)
    activite_id = _entier(request.POST.get("activite"), None)
    indicateurs = Indicateur.objects.filter(
        activite__objectif_specifique__objectif_global__exercice=exercice,
        activite__objectif_specifique__objectif_global__service=service,
    )
    erreurs = []
    valeurs = {}
    suppressions = []
    for indicateur in indicateurs:
        cle = f"valeur_{indicateur.pk}"
        if cle not in request.POST:
            continue
        brut = (request.POST.get(cle) or "").strip()
        if brut == "":
            suppressions.append(indicateur.pk)
            continue
        try:
            valeur = _decimal(brut)
        except (InvalidOperation, ValueError):
            erreurs.append(f"{indicateur.code} : « {brut} » n'est pas un nombre valide.")
            continue
        if valeur < 0:
            erreurs.append(f"{indicateur.code} : la valeur ne peut pas être négative.")
            continue
        commentaire = (request.POST.get(f"commentaire_{indicateur.pk}") or "").strip()
        valeurs[indicateur.pk] = (valeur, commentaire)

    if erreurs:
        for erreur in erreurs:
            messages.error(request, erreur)
        return redirect(_url_suivi(exercice, trimestre, activite_id))

    with transaction.atomic():
        for indicateur_pk, (valeur, commentaire) in valeurs.items():
            Realisation.objects.update_or_create(
                indicateur_id=indicateur_pk,
                trimestre=trimestre,
                defaults={
                    "valeur": valeur,
                    "commentaire": commentaire,
                    "modifie_par": request.user,
                },
            )
        supprimees = 0
        if suppressions:
            supprimees, _ = Realisation.objects.filter(
                indicateur_id__in=suppressions,
                trimestre=trimestre,
            ).delete()
        AuditLog.objects.create(
            utilisateur=request.user,
            action="saisie",
            entite="realisation",
            entite_id=f"{exercice.annee}-T{trimestre}",
            apres={
                "nombre_indicateurs": len(valeurs),
                "valeurs_effacees": supprimees,
            },
        )

    if valeurs or supprimees:
        morceaux = []
        if valeurs:
            morceaux.append(f"{len(valeurs)} valeur(s) enregistrée(s)")
        if supprimees:
            morceaux.append(f"{supprimees} valeur(s) effacée(s)")
        messages.success(
            request, f"{' et '.join(morceaux)} pour le T{trimestre}."
        )
    else:
        messages.info(request, "Aucune valeur modifiée.")
    return redirect(_url_suivi(exercice, trimestre, activite_id))
