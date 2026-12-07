"""Vues de gestion du plan de travail annuel."""

from collections import defaultdict
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render

from core.audit import journaliser
from core.filtres import (
    memoriser_filtres,
    oublier_filtres,
    valeur_filtre,
    valeur_session_filtre,
)
from organisation.models import Service

from .forms import ActiviteForm, BudgetForm, IndicateurForm, ObjectifGlobalForm, ObjectifSpecifiqueForm
from .models import Activite, Budget, Exercice, Indicateur, ObjectifGlobal, ObjectifSpecifique


def exercice_courant():
    return Exercice.par_defaut()


def _entier(valeur, defaut=None):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return defaut


def exercice_depuis_requete(request):
    pk = _entier(request.GET.get("exercice") or request.POST.get("exercice"))
    if pk:
        exercice = Exercice.objects.filter(pk=pk).first()
        if exercice is not None:
            return exercice
    pk = _entier(valeur_session_filtre(request, "exercice"))
    if pk:
        exercice = Exercice.objects.filter(pk=pk).first()
        if exercice is not None:
            return exercice
    return exercice_courant()


def service_du_chef(user):
    if not user.est_chef_service or not user.service_id:
        raise PermissionDenied("Cette action est réservée aux chefs de service.")
    return user.service


def verifier_ecriture(request, exercice):
    if not request.user.est_chef_service:
        raise PermissionDenied("Le directeur et l'administrateur sont en lecture seule sur les plans.")
    if exercice.est_cloture:
        messages.error(request, f"L'exercice {exercice.annee} est clôturé : aucune écriture n'est possible.")
        return False
    return True


def _service_du_plan(request):
    if request.user.est_chef_service:
        service = request.user.service
        if service is None:
            raise PermissionDenied("Aucun service n'est rattaché à votre compte.")
        return service
    services = Service.objects.filter(actif=True).select_related("direction").order_by("code")
    service_id = _entier(request.GET.get("service"))
    if service_id:
        return get_object_or_404(services, pk=service_id)
    service_id = _entier(valeur_session_filtre(request, "service"))
    if service_id:
        service = services.filter(pk=service_id).first()
        if service is not None:
            return service
    return services.first()


@login_required
def plan(request):
    if request.GET.get("reinitialiser") == "1":
        oublier_filtres(request)
        return redirect("plan")

    memoriser_filtres(request)

    exercice = exercice_depuis_requete(request)
    if exercice is None:
        return render(request, "dashboard/sans_exercice.html")

    service = _service_du_plan(request)
    if service is None:
        messages.warning(request, "Aucun service actif n'est disponible.")
        return render(request, "dashboard/sans_exercice.html")

    trimestre = _entier(valeur_filtre(request, "trimestre"))
    if trimestre not in (1, 2, 3, 4):
        trimestre = None

    activites_qs = Activite.objects.select_related("budget")
    objectifs_qs = ObjectifGlobal.objects.filter(exercice=exercice, service=service)
    objectifs_specifiques_qs = ObjectifSpecifique.objects.all()
    if trimestre is not None:
        activites_qs = activites_qs.filter(trimestre=trimestre)
        objectifs_qs = objectifs_qs.filter(
            objectifs_specifiques__activites__trimestre=trimestre
        ).distinct()
        objectifs_specifiques_qs = objectifs_specifiques_qs.filter(
            activites__trimestre=trimestre
        ).distinct()

    objectifs = (
        objectifs_qs.prefetch_related(
            Prefetch(
                "objectifs_specifiques",
                queryset=objectifs_specifiques_qs.prefetch_related(
                    Prefetch("activites", queryset=activites_qs)
                ),
            )
        )
        .order_by("ordre", "code")
    )

    objectifs = list(objectifs)
    plan_total_os = 0
    plan_total_activites = 0
    plan_budgets = defaultdict(lambda: Decimal("0"))
    plan_statuts = {code: 0 for code, _ in Activite.Statut.choices}
    for objectif in objectifs:
        objectifs_specifiques = list(objectif.objectifs_specifiques.all())
        activites = [
            activite
            for objectif_specifique in objectifs_specifiques
            for activite in objectif_specifique.activites.all()
        ]
        budgets = defaultdict(lambda: Decimal("0"))
        for activite in activites:
            budget = getattr(activite, "budget", None)
            if budget and budget.montant_estime is not None:
                budgets[budget.devise or "—"] += budget.montant_estime
                plan_budgets[budget.devise or "—"] += budget.montant_estime
            plan_statuts[activite.statut] += 1
        objectif.nb_os = len(objectifs_specifiques)
        objectif.nb_activites = len(activites)
        objectif.budgets = [
            {"devise": devise, "montant": montant}
            for devise, montant in sorted(budgets.items())
        ]
        plan_total_os += objectif.nb_os
        plan_total_activites += objectif.nb_activites

    context = {
        "exercice": exercice,
        "exercices": Exercice.objects.order_by("-annee"),
        "service": service,
        "services": Service.objects.filter(actif=True).select_related("direction").order_by("code"),
        "objectifs": objectifs,
        "trimestre": trimestre,
        "trimestres": range(1, 5),
        "peut_modifier": request.user.est_chef_service and not exercice.est_cloture,
        "est_chef": request.user.est_chef_service,
        "plan_total_os": plan_total_os,
        "plan_total_activites": plan_total_activites,
        "plan_budgets": [
            {"devise": devise, "montant": montant}
            for devise, montant in sorted(plan_budgets.items())
        ],
        "plan_statuts": [
            {"code": code, "libelle": libelle, "nombre": plan_statuts[code]}
            for code, libelle in Activite.Statut.choices
            if plan_statuts[code]
        ],
    }
    return render(request, "pta/plan.html", context)


@login_required
def objectif_global_create(request):
    exercice = exercice_depuis_requete(request)
    if exercice is None or not verifier_ecriture(request, exercice):
        return redirect("plan")
    service = service_du_chef(request.user)
    form = ObjectifGlobalForm(
        request.POST or None,
        exercice=exercice,
        service=service,
    )
    if form.is_valid():
        objectif = form.save(commit=False)
        objectif.exercice = exercice
        objectif.service = service
        objectif.save()
        journaliser(request, "creation", "objectif_global", objectif.pk, apres={"code": objectif.code, "libelle": objectif.libelle})
        messages.success(request, "Objectif global créé.")
        return redirect("plan")
    return render(
        request,
        "pta/form.html",
        {"form": form, "titre": "Nouvel objectif global", "sous_titre": f"PTA {exercice.annee} — {service.code}"},
    )


@login_required
def objectif_global_update(request, pk):
    objectif = get_object_or_404(ObjectifGlobal, pk=pk)
    if objectif.service_id != service_du_chef(request.user).pk:
        raise PermissionDenied
    if not verifier_ecriture(request, objectif.exercice):
        return redirect("plan")
    avant = {"code": objectif.code, "libelle": objectif.libelle, "ordre": objectif.ordre}
    form = ObjectifGlobalForm(
        request.POST or None,
        instance=objectif,
        exercice=objectif.exercice,
        service=objectif.service,
    )
    if form.is_valid():
        form.save()
        journaliser(request, "modification", "objectif_global", objectif.pk, avant=avant)
        messages.success(request, "Objectif global modifié.")
        return redirect("plan")
    return render(
        request,
        "pta/form.html",
        {"form": form, "titre": "Modifier l'objectif global", "sous_titre": str(objectif)},
    )


@login_required
def objectif_global_delete(request, pk):
    objectif = get_object_or_404(ObjectifGlobal, pk=pk)
    if objectif.service_id != service_du_chef(request.user).pk:
        raise PermissionDenied
    if not verifier_ecriture(request, objectif.exercice):
        return redirect("plan")
    if request.method == "POST":
        libelle = str(objectif)
        objectif.delete()
        journaliser(request, "suppression", "objectif_global", pk, avant={"libelle": libelle})
        messages.success(request, "Objectif global supprimé.")
        return redirect("plan")
    return render(
        request,
        "pta/confirm_delete.html",
        {
            "titre": "Supprimer l'objectif global",
            "objet": objectif,
            "avertissement": "Tous les objectifs spécifiques, activités, indicateurs, budgets et réalisations rattachés seront supprimés.",
            "retour": "plan",
        },
    )


@login_required
def objectif_specifique_create(request):
    exercice = exercice_depuis_requete(request)
    if exercice is None or not verifier_ecriture(request, exercice):
        return redirect("plan")
    service = service_du_chef(request.user)
    global_id = _entier(request.GET.get("global") or request.POST.get("global"))
    objectif_global = get_object_or_404(
        ObjectifGlobal,
        pk=global_id,
        exercice=exercice,
        service=service,
    )
    form = ObjectifSpecifiqueForm(
        request.POST or None,
        objectif_global=objectif_global,
    )
    if form.is_valid():
        objectif = form.save(commit=False)
        objectif.objectif_global = objectif_global
        objectif.save()
        journaliser(request, "creation", "objectif_specifique", objectif.pk, apres={"code": objectif.code})
        messages.success(request, "Objectif spécifique créé.")
        return redirect("plan")
    return render(
        request,
        "pta/form.html",
        {
            "form": form,
            "titre": "Nouvel objectif spécifique",
            "sous_titre": str(objectif_global),
            "champs_caches": {"global": objectif_global.pk},
        },
    )


@login_required
def objectif_specifique_update(request, pk):
    objectif = get_object_or_404(ObjectifSpecifique, pk=pk)
    if objectif.objectif_global.service_id != service_du_chef(request.user).pk:
        raise PermissionDenied
    if not verifier_ecriture(request, objectif.objectif_global.exercice):
        return redirect("plan")
    form = ObjectifSpecifiqueForm(
        request.POST or None,
        instance=objectif,
        objectif_global=objectif.objectif_global,
    )
    if form.is_valid():
        form.save()
        journaliser(request, "modification", "objectif_specifique", objectif.pk)
        messages.success(request, "Objectif spécifique modifié.")
        return redirect("plan")
    return render(
        request,
        "pta/form.html",
        {"form": form, "titre": "Modifier l'objectif spécifique", "sous_titre": str(objectif)},
    )


@login_required
def objectif_specifique_delete(request, pk):
    objectif = get_object_or_404(ObjectifSpecifique, pk=pk)
    if objectif.objectif_global.service_id != service_du_chef(request.user).pk:
        raise PermissionDenied
    if not verifier_ecriture(request, objectif.objectif_global.exercice):
        return redirect("plan")
    if request.method == "POST":
        objectif.delete()
        journaliser(request, "suppression", "objectif_specifique", pk)
        messages.success(request, "Objectif spécifique supprimé.")
        return redirect("plan")
    return render(
        request,
        "pta/confirm_delete.html",
        {
            "titre": "Supprimer l'objectif spécifique",
            "objet": objectif,
            "avertissement": "Les activités, indicateurs, budgets et réalisations rattachés seront supprimés.",
            "retour": "plan",
        },
    )


@login_required
def activite_create(request):
    exercice = exercice_depuis_requete(request)
    if exercice is None or not verifier_ecriture(request, exercice):
        return redirect("plan")
    service = service_du_chef(request.user)
    initial = {}
    os_id = _entier(request.GET.get("os"))
    if os_id:
        objectif_specifique = get_object_or_404(
            ObjectifSpecifique,
            pk=os_id,
            objectif_global__exercice=exercice,
            objectif_global__service=service,
        )
        initial["objectif_specifique"] = objectif_specifique
    form = ActiviteForm(request.POST or None, user=request.user, exercice=exercice, initial=initial)
    if form.is_valid():
        activite = form.save()
        Budget.objects.get_or_create(activite=activite)
        journaliser(request, "creation", "activite", activite.pk, apres={"libelle": activite.libelle})
        messages.success(request, "Activité créée.")
        return redirect("plan")
    return render(
        request,
        "pta/form.html",
        {"form": form, "titre": "Nouvelle activité", "sous_titre": f"PTA {exercice.annee} — {service.code}"},
    )


@login_required
def activite_update(request, pk):
    activite = get_object_or_404(Activite, pk=pk)
    if activite.service.pk != service_du_chef(request.user).pk:
        raise PermissionDenied
    if not verifier_ecriture(request, activite.exercice):
        return redirect("plan")
    form = ActiviteForm(request.POST or None, instance=activite, user=request.user, exercice=activite.exercice)
    if form.is_valid():
        form.save()
        journaliser(request, "modification", "activite", activite.pk)
        messages.success(request, "Activité modifiée.")
        return redirect("plan")
    return render(
        request,
        "pta/form.html",
        {"form": form, "titre": "Modifier l'activité", "sous_titre": str(activite)},
    )


@login_required
def activite_delete(request, pk):
    activite = get_object_or_404(Activite, pk=pk)
    if activite.service.pk != service_du_chef(request.user).pk:
        raise PermissionDenied
    if not verifier_ecriture(request, activite.exercice):
        return redirect("plan")
    if activite.indicateurs.filter(realisations__isnull=False).exists():
        messages.error(
            request,
            "Cette activité possède des réalisations : annulez-la au lieu de la supprimer.",
        )
        return redirect("plan")
    if request.method == "POST":
        activite.delete()
        journaliser(request, "suppression", "activite", pk)
        messages.success(request, "Activité supprimée.")
        return redirect("plan")
    return render(
        request,
        "pta/confirm_delete.html",
        {
            "titre": "Supprimer l'activité",
            "objet": activite,
            "avertissement": "Les indicateurs et le budget rattachés seront supprimés. Les réalisations empêchent la suppression.",
            "retour": "plan",
        },
    )


@login_required
def indicateur_create(request, pk):
    activite = get_object_or_404(Activite, pk=pk)
    if activite.service.pk != service_du_chef(request.user).pk:
        raise PermissionDenied
    if not verifier_ecriture(request, activite.exercice):
        return redirect("plan")
    form = IndicateurForm(request.POST or None, activite=activite)
    if form.is_valid():
        indicateur = form.save(commit=False)
        indicateur.activite = activite
        indicateur.save()
        journaliser(request, "creation", "indicateur", indicateur.pk, apres={"code": indicateur.code})
        messages.success(request, "Indicateur créé.")
        return redirect("plan")
    return render(
        request,
        "pta/form.html",
        {"form": form, "titre": "Nouvel indicateur", "sous_titre": str(activite)},
    )


@login_required
def indicateur_update(request, pk):
    indicateur = get_object_or_404(Indicateur, pk=pk)
    if indicateur.activite.service.pk != service_du_chef(request.user).pk:
        raise PermissionDenied
    if not verifier_ecriture(request, indicateur.activite.exercice):
        return redirect("plan")
    form = IndicateurForm(
        request.POST or None,
        instance=indicateur,
        activite=indicateur.activite,
    )
    if form.is_valid():
        form.save()
        journaliser(request, "modification", "indicateur", indicateur.pk)
        messages.success(request, "Indicateur modifié.")
        return redirect("plan")
    return render(
        request,
        "pta/form.html",
        {"form": form, "titre": "Modifier l'indicateur", "sous_titre": str(indicateur)},
    )


@login_required
def indicateur_delete(request, pk):
    indicateur = get_object_or_404(Indicateur, pk=pk)
    if indicateur.activite.service.pk != service_du_chef(request.user).pk:
        raise PermissionDenied
    if not verifier_ecriture(request, indicateur.activite.exercice):
        return redirect("plan")
    if indicateur.realisations.exists():
        messages.error(request, "Cet indicateur possède des réalisations : il ne peut pas être supprimé.")
        return redirect("plan")
    if request.method == "POST":
        activite_pk = indicateur.activite_id
        indicateur.delete()
        journaliser(request, "suppression", "indicateur", pk)
        messages.success(request, "Indicateur supprimé.")
        return redirect("plan")
    return render(
        request,
        "pta/confirm_delete.html",
        {"titre": "Supprimer l'indicateur", "objet": indicateur, "avertissement": "Cette action est définitive.", "retour": "plan"},
    )


@login_required
def budget_update(request, pk):
    activite = get_object_or_404(Activite, pk=pk)
    if activite.service.pk != service_du_chef(request.user).pk:
        raise PermissionDenied
    if not verifier_ecriture(request, activite.exercice):
        return redirect("plan")
    budget, _ = Budget.objects.get_or_create(activite=activite)
    form = BudgetForm(request.POST or None, instance=budget)
    if form.is_valid():
        form.save()
        journaliser(request, "modification", "budget", activite.pk)
        messages.success(request, "Budget enregistré.")
        return redirect("plan")
    return render(
        request,
        "pta/form.html",
        {
            "form": form,
            "titre": "Budget estimatif",
            "sous_titre": str(activite),
            "note": "Le budget estimatif est conservé dans sa devise. Les financements État, PTF et Autres sont exprimés en Ariary.",
        },
    )
