"""Vues d'import et d'export du canevas Excel."""

from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render

from organisation.models import Service
from pta.models import Exercice, ObjectifGlobal

from .excel_export import exporter_consolide, exporter_service
from .forms import ImportCanevasForm
from .models import ImportBatch
from .services import (
    ImportErreur,
    appliquer,
    parse_canevas,
    resoudre_exercice,
    resoudre_service,
)


def _verifier_chef(request):
    if not request.user.est_chef_service or request.user.service_id is None:
        raise PermissionDenied("L'import du canevas est réservé aux chefs de service.")


def _entier(valeur, defaut=None):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return defaut


def _batch_autorise(request, batch):
    if request.user.est_chef_service and batch.service_id == request.user.service_id:
        return
    if request.user.est_admin:
        return
    raise PermissionDenied


def _mode_effectif(mode, plan_existe, codes_presents):
    if mode == "auto":
        if not plan_existe:
            return "creation", None
        if codes_presents:
            return "mise_a_jour", None
        return None, (
            "Un plan existe déjà et le fichier ne contient pas les codes techniques. "
            "Choisissez le mode remplacement ou exportez le plan pour obtenir un fichier avec codes."
        )
    if mode == "creation" and plan_existe:
        return None, "Un plan existe déjà : choisissez la mise à jour ou le remplacement."
    if mode == "mise_a_jour" and plan_existe and not codes_presents:
        return None, (
            "La mise à jour exige les codes techniques de l'export. "
            "Utilisez un export récent ou le mode remplacement."
        )
    if mode == "mise_a_jour" and not plan_existe:
        return "creation", None
    return mode, None


@login_required
def import_canevas(request):
    _verifier_chef(request)
    formulaire = ImportCanevasForm(request.POST or None, request.FILES or None)
    erreurs_analyse = []
    avertissements = []
    resultat = None

    if request.method == "POST" and formulaire.is_valid():
        resultat = parse_canevas(request.FILES["fichier"])
        erreurs_analyse = list(resultat.erreurs)
        avertissements = list(resultat.avertissements)
        service = resoudre_service(resultat)
        exercice = resoudre_exercice(resultat)
        if service is None:
            erreurs_analyse.append(
                f"Le service « {resultat.service_code or resultat.service_nom or 'inconnu'} » n'existe pas. "
                "Créez-le dans l'administration avant l'import."
            )
        elif service.pk != request.user.service_id:
            erreurs_analyse.append("Le fichier concerne un autre service que le vôtre.")
        if exercice is None and resultat.annee is not None:
            erreurs_analyse.append(
                f"L'exercice {resultat.annee} n'existe pas. Créez-le dans l'administration avant l'import."
            )
        if exercice is not None and exercice.est_cloture:
            erreurs_analyse.append(f"L'exercice {exercice.annee} est clôturé : l'import est impossible.")

        if not erreurs_analyse and service and exercice:
            plan_existe = ObjectifGlobal.objects.filter(exercice=exercice, service=service).exists()
            mode, erreur_mode = _mode_effectif(
                formulaire.cleaned_data["mode"],
                plan_existe,
                resultat.codes_techniques_presents,
            )
            if erreur_mode:
                erreurs_analyse.append(erreur_mode)
            else:
                rapport = resultat.resume()
                rapport["mode_demande"] = formulaire.cleaned_data["mode"]
                rapport["mode_retenu"] = mode
                rapport["plan_existant"] = plan_existe
                lot = ImportBatch.objects.create(
                    service=service,
                    exercice=exercice,
                    fichier=request.FILES["fichier"],
                    mode=mode,
                    statut=ImportBatch.Statut.ANALYSE,
                    rapport=rapport,
                    cree_par=request.user,
                )
                return redirect("import_apercu", pk=lot.pk)

    historique = (
        ImportBatch.objects.filter(service=request.user.service)
        .select_related("exercice")
        .order_by("-cree_le")[:8]
    )
    return render(
        request,
        "imports/import.html",
        {
            "formulaire": formulaire,
            "erreurs_analyse": erreurs_analyse,
            "avertissements": avertissements,
            "resultat": resultat,
            "resume": resultat.resume() if resultat else None,
            "historique": historique,
            "exercices": Exercice.objects.order_by("-annee"),
        },
    )


@login_required
def import_apercu(request, pk):
    lot = get_object_or_404(
        ImportBatch.objects.select_related("service", "exercice", "cree_par"), pk=pk
    )
    _batch_autorise(request, lot)
    rapport = lot.rapport or {}
    peut_appliquer = (
        lot.statut == ImportBatch.Statut.ANALYSE
        and not rapport.get("erreurs")
        and request.user.est_chef_service
        and lot.service_id == request.user.service_id
    )
    return render(
        request,
        "imports/apercu.html",
        {
            "lot": lot,
            "rapport": rapport,
            "erreurs": rapport.get("erreurs", []),
            "avertissements": rapport.get("avertissements", []),
            "apercu": rapport.get("apercu", []),
            "peut_appliquer": peut_appliquer,
        },
    )


@login_required
def import_appliquer(request, pk):
    if request.method != "POST":
        return redirect("import_apercu", pk=pk)
    lot = get_object_or_404(
        ImportBatch.objects.select_related("service", "exercice"), pk=pk
    )
    _batch_autorise(request, lot)
    if not request.user.est_chef_service or lot.service_id != request.user.service_id:
        raise PermissionDenied("Seul le chef de service peut appliquer cet import.")
    if lot.statut != ImportBatch.Statut.ANALYSE:
        messages.warning(request, "Ce lot d'import n'est plus applicable.")
        return redirect("import_apercu", pk=pk)
    if lot.exercice.est_cloture:
        messages.error(request, f"L'exercice {lot.exercice.annee} est clôturé : l'import est impossible.")
        return redirect("import_apercu", pk=pk)

    resultat = parse_canevas(lot.fichier.path)
    if resultat.erreurs:
        rapport = lot.rapport or {}
        rapport["erreurs"] = resultat.erreurs
        lot.statut = ImportBatch.Statut.ERREUR
        lot.rapport = rapport
        lot.save(update_fields=["statut", "rapport", "modifie_le"])
        messages.error(request, "Le fichier contient des erreurs : rien n'a été enregistré.")
        return redirect("import_apercu", pk=pk)

    try:
        compteurs = appliquer(
            resultat,
            lot.service,
            lot.exercice,
            lot.mode,
            utilisateur=request.user,
        )
    except ImportErreur as exc:
        rapport = lot.rapport or {}
        rapport["erreurs"] = [str(exc)]
        lot.statut = ImportBatch.Statut.ERREUR
        lot.rapport = rapport
        lot.save(update_fields=["statut", "rapport", "modifie_le"])
        messages.error(request, str(exc))
        return redirect("import_apercu", pk=pk)

    rapport = lot.rapport or {}
    rapport["application"] = compteurs
    lot.statut = ImportBatch.Statut.APPLIQUE
    lot.rapport = rapport
    lot.save(update_fields=["statut", "rapport", "modifie_le"])
    messages.success(
        request,
        f"Import appliqué : {compteurs['activites_creees']} activité(s) créée(s), "
        f"{compteurs['activites_mises_a_jour']} mise(s) à jour.",
    )
    return redirect("import_apercu", pk=pk)


@login_required
def import_annuler(request, pk):
    if request.method != "POST":
        return redirect("import_apercu", pk=pk)
    lot = get_object_or_404(ImportBatch, pk=pk)
    _batch_autorise(request, lot)
    if not request.user.est_chef_service or lot.service_id != request.user.service_id:
        raise PermissionDenied("Seul le chef de service peut annuler cet import.")
    if lot.statut != ImportBatch.Statut.ANALYSE:
        messages.warning(request, "Seul un import en attente peut être annulé.")
        return redirect("import_apercu", pk=pk)
    lot.statut = ImportBatch.Statut.ANNULE
    lot.save(update_fields=["statut", "modifie_le"])
    messages.info(request, "Import annulé : aucune donnée n'a été modifiée.")
    return redirect("import_apercu", pk=pk)


@login_required
def export_canevas(request):
    exercice_id = _entier(request.GET.get("exercice"))
    exercice = (
        Exercice.objects.filter(pk=exercice_id).first()
        if exercice_id
        else None
    )
    if exercice is None:
        if exercice_id:
            messages.warning(request, "L'exercice demandé n'existe pas.")
        return render(
            request,
            "imports/export_selection.html",
            {
                "exercices": Exercice.objects.order_by("-annee"),
                "service_id": request.GET.get("service", ""),
            },
        )

    service_id = _entier(request.GET.get("service"))
    if request.user.est_chef_service:
        service = request.user.service
        if service is None:
            raise PermissionDenied("Aucun service n'est rattaché à votre compte.")
        if service_id and service_id != service.pk:
            raise PermissionDenied("Vous ne pouvez exporter que le plan de votre service.")
        classeur = exporter_service(service, exercice)
        nom = f"PTA_{exercice.annee}_{service.code}.xlsx"
    else:
        services = Service.objects.filter(actif=True).select_related("direction").order_by("direction__code", "code")
        if service_id:
            service = get_object_or_404(services, pk=service_id)
            classeur = exporter_service(service, exercice)
            nom = f"PTA_{exercice.annee}_{service.code}.xlsx"
        else:
            classeur = exporter_consolide(exercice, list(services))
            nom = f"PTA_{exercice.annee}_consolide.xlsx"

    flux = BytesIO()
    classeur.save(flux)
    flux.seek(0)
    return FileResponse(
        flux,
        as_attachment=True,
        filename=nom,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
