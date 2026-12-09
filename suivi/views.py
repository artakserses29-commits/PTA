"""Saisie et consultation du suivi trimestriel."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Sum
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


def _baseline(valeur):
    """Convertit la baseline, stockée en texte, sans faire échouer la page."""
    texte = (valeur or "").replace("\u00a0", "").replace(" ", "").replace(",", ".")
    if not texte:
        return Decimal("0")
    try:
        return Decimal(texte)
    except (InvalidOperation, ValueError):
        return None


def _url_suivi(exercice, trimestre, activite=None):
    url = f"{reverse('suivi')}?exercice={exercice.pk}&trimestre={trimestre}"
    if activite:
        url += f"&activite={activite}"
    return url


def _entier_arrondi(valeur):
    return int((valeur or Decimal("0")).to_integral_value(rounding=ROUND_HALF_UP))


def _ajuster_precedents(realisations, trimestre, cumul):
    """Réduit les réalisations antérieures quand le cumul saisi est plus faible.

    L'excédent est retiré en commençant par le trimestre antérieur le plus récent,
    afin que la somme des trimestres précédents corresponde exactement au cumul
    demandé. Renvoie les réalisations modifiées.
    """
    excedent = (
        sum(
            (
                realisation.valeur
                for realisation in realisations
                if realisation.trimestre < trimestre
            ),
            Decimal("0"),
        )
        - cumul
    )
    if excedent <= 0:
        return []
    ajustees = []
    for realisation in sorted(
        (
            realisation
            for realisation in realisations
            if realisation.trimestre < trimestre and realisation.valeur > 0
        ),
        key=lambda realisation: realisation.trimestre,
        reverse=True,
    ):
        if excedent <= 0:
            break
        reduction = min(realisation.valeur, excedent)
        realisation.valeur -= reduction
        excedent -= reduction
        ajustees.append(realisation)
    return ajustees


def _mettre_a_jour_statuts(activites):
    """Passe les activités à « Terminé » quand toutes leurs cibles sont atteintes.

    Le reste est calculé sur le cumul annuel des réalisations, rapporté à la
    cible annuelle de chaque indicateur. Une activité sans indicateur mesurable,
    ou annulée, n'est pas modifiée.
    """
    activites = [activite for activite in activites if activite is not None]
    if not activites:
        return 0
    indicateurs = list(
        Indicateur.objects.filter(activite__in=activites).only(
            "pk", "activite_id", "cible_annuelle"
        )
    )
    cumuls = {
        ligne["indicateur_id"]: ligne["total"] or Decimal("0")
        for ligne in Realisation.objects.filter(
            indicateur_id__in=[indicateur.pk for indicateur in indicateurs],
        )
        .values("indicateur_id")
        .annotate(total=Sum("valeur"))
    }
    par_activite = {}
    for indicateur in indicateurs:
        par_activite.setdefault(indicateur.activite_id, []).append(indicateur)

    modifies = 0
    for activite in activites:
        if activite.statut == Activite.Statut.ANNULE:
            continue
        mesurables = [
            indicateur
            for indicateur in par_activite.get(activite.pk, [])
            if (indicateur.cible_annuelle or Decimal("0")) > 0
        ]
        if not mesurables:
            continue
        termine = all(
            _entier_arrondi(cumuls.get(indicateur.pk, Decimal("0")))
            >= _entier_arrondi(indicateur.cible_annuelle)
            for indicateur in mesurables
        )
        statut = Activite.Statut.TERMINE if termine else Activite.Statut.EN_COURS
        if activite.statut != statut:
            activite.statut = statut
            activite.save(update_fields=["statut"])
            modifies += 1
    return modifies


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
            baseline = _baseline(ligne["indicateur"].baseline)
            cumul_entier = int(
                ligne["cumul"].to_integral_value(rounding=ROUND_HALF_UP)
            )
            cible_entier = int(
                (ligne["indicateur"].cible_annuelle or Decimal("0")).to_integral_value(
                    rounding=ROUND_HALF_UP
                )
            )
            ligne["cumul_entier"] = cumul_entier
            ligne["cible_entier"] = cible_entier
            ligne["baseline_actuelle"] = (
                int(baseline.to_integral_value(rounding=ROUND_HALF_UP)) + cumul_entier
                if baseline is not None
                else None
            )
            ligne["reste"] = max(cible_entier - cumul_entier, 0)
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
    indicateurs = list(
        Indicateur.objects.filter(
            activite__objectif_specifique__objectif_global__exercice=exercice,
            activite__objectif_specifique__objectif_global__service=service,
        )
        .select_related("activite")
        .prefetch_related("realisations")
    )
    indicateurs_par_pk = {indicateur.pk: indicateur for indicateur in indicateurs}
    erreurs = []
    valeurs = {}
    cibles = {}
    suppressions = []
    ajustements = []
    for indicateur in indicateurs:
        cle = f"valeur_{indicateur.pk}"
        if cle not in request.POST:
            continue
        brut = (request.POST.get(cle) or "").strip()
        realisations = list(indicateur.realisations.all())
        courante = next(
            (realisation for realisation in realisations if realisation.trimestre == trimestre),
            None,
        )
        precedent = sum(
            (
                realisation.valeur
                for realisation in realisations
                if realisation.trimestre < trimestre
            ),
            Decimal("0"),
        )
        cible = indicateur.cible_annuelle or Decimal("0")
        cle_cible = f"cible_{indicateur.pk}"
        if cle_cible in request.POST:
            brut_cible = (request.POST.get(cle_cible) or "").strip()
            if brut_cible == "":
                erreurs.append(
                    f"{indicateur.code} : la cible annuelle est obligatoire."
                )
                continue
            try:
                cible = _decimal(brut_cible)
            except (InvalidOperation, ValueError):
                erreurs.append(
                    f"{indicateur.code} : la cible annuelle « {brut_cible} » "
                    "n'est pas un nombre valide."
                )
                continue
            if cible < 0:
                erreurs.append(
                    f"{indicateur.code} : la cible annuelle ne peut pas être négative."
                )
                continue
            if cible != cible.to_integral_value():
                erreurs.append(
                    f"{indicateur.code} : la cible annuelle doit être un nombre entier."
                )
                continue
        if brut == "":
            if precedent > cible:
                erreurs.append(
                    f"{indicateur.code} : le réalisé cumulé ({precedent}) dépasse "
                    f"la cible annuelle ({cible})."
                )
                continue
            suppressions.append(indicateur.pk)
            continue
        try:
            cumul = _decimal(brut)
        except (InvalidOperation, ValueError):
            erreurs.append(f"{indicateur.code} : « {brut} » n'est pas un nombre valide.")
            continue
        if cumul < 0:
            erreurs.append(f"{indicateur.code} : la valeur ne peut pas être négative.")
            continue
        if cumul != cumul.to_integral_value():
            erreurs.append(f"{indicateur.code} : la valeur doit être un nombre entier.")
            continue
        if cumul > cible:
            erreurs.append(
                f"{indicateur.code} : le réalisé cumulé ({cumul}) ne peut pas "
                f"dépasser la cible annuelle ({cible})."
            )
            continue
        valeur = cumul - precedent
        if valeur < 0:
            # Le cumul saisi est inférieur au cumul précédent : on réduit les
            # trimestres antérieurs pour rester dans la plage 0..cible.
            ajustements.extend(_ajuster_precedents(realisations, trimestre, cumul))
            valeur = 0
        if cible != (indicateur.cible_annuelle or Decimal("0")):
            cibles[indicateur.pk] = (cible, indicateur)
        if f"commentaire_{indicateur.pk}" in request.POST:
            commentaire = (
                request.POST.get(f"commentaire_{indicateur.pk}") or ""
            ).strip()
        else:
            commentaire = courante.commentaire if courante else ""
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
        for cible, indicateur in cibles.values():
            indicateur.cible_annuelle = cible
            indicateur.save(update_fields=["cible_annuelle"])
            activite = indicateur.activite
            activite.cible_annuelle = int(cible)
            activite.save(update_fields=["cible_annuelle"])
        for realisation in ajustements:
            realisation.modifie_par = request.user
            realisation.save(
                update_fields=["valeur", "modifie_par", "modifie_le"]
            )
        supprimees = 0
        if suppressions:
            supprimees, _ = Realisation.objects.filter(
                indicateur_id__in=suppressions,
                trimestre=trimestre,
            ).delete()
        activites_touchees = {
            indicateurs_par_pk[pk].activite
            for pk in set(valeurs) | set(cibles) | set(suppressions)
        }
        statuts_modifies = _mettre_a_jour_statuts(activites_touchees)
        AuditLog.objects.create(
            utilisateur=request.user,
            action="saisie",
            entite="realisation",
            entite_id=f"{exercice.annee}-T{trimestre}",
            apres={
                "nombre_indicateurs": len(valeurs),
                "valeurs_effacees": supprimees,
                "cibles_modifiees": len(cibles),
                "realisations_ajustees": len(ajustements),
                "statuts_modifies": statuts_modifies,
            },
        )

    if valeurs or supprimees or cibles:
        morceaux = []
        if valeurs:
            morceaux.append(f"{len(valeurs)} valeur(s) enregistrée(s)")
        if supprimees:
            morceaux.append(f"{supprimees} valeur(s) effacée(s)")
        if ajustements:
            morceaux.append(
                f"{len(ajustements)} réalisation(s) antérieure(s) ajustée(s)"
            )
        if cibles:
            morceaux.append(f"{len(cibles)} cible(s) modifiée(s)")
        if statuts_modifies:
            morceaux.append(f"{statuts_modifies} statut(s) mis à jour")
        messages.success(
            request, f"{' et '.join(morceaux)} pour le T{trimestre}."
        )
    else:
        messages.info(request, "Aucune valeur modifiée.")
    return redirect(_url_suivi(exercice, trimestre, activite_id))
