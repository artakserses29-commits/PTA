"""Vues du back-office d'administration intégré."""

import json
import os
import re
from datetime import datetime

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, IntegerField, Prefetch, Q, Value
from django.db.models.deletion import ProtectedError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User
from core.audit import journaliser
from core.models import AuditLog
from imports.models import ImportBatch
from organisation.models import Direction, Service
from pta.models import Activite, Exercice, Indicateur, ObjectifGlobal, ObjectifSpecifique
from suivi.models import Realisation

from .decorators import admin_requis
from .forms import (
    ClotureExerciceForm,
    CompteForm,
    DirectionForm,
    ExerciceForm,
    MotDePasseForm,
    ServiceForm,
    SuppressionExerciceForm,
)

ACTIONS_AUDIT = {
    "creation": "Création",
    "modification": "Modification",
    "suppression": "Suppression",
    "desactivation": "Désactivation",
    "reactivation": "Réactivation",
    "reinitialisation_mot_de_passe": "Réinitialisation du mot de passe",
    "cloture": "Clôture",
    "reouverture": "Réouverture",
    "changement_annee": "Changement d'année",
    "changement_courant": "Changement d'exercice courant",
    "import": "Import Excel",
    "saisie": "Saisie de suivi",
}

ENTITES_AUDIT = {
    "utilisateur": "Compte",
    "direction": "Direction",
    "service": "Service",
    "exercice": "Exercice",
    "plan": "Plan",
    "objectif_global": "Objectif global",
    "objectif_specifique": "Objectif spécifique",
    "activite": "Activité",
    "indicateur": "Indicateur",
    "budget": "Budget",
    "realisation": "Réalisation",
}

SECTIONS_ADMIN = {
    "comptes": "Comptes & accès",
    "exercices": "Exercices",
    "structure": "Structure",
    "journal": "Journal d'audit",
    "imports": "Imports",
}

CHAMPS_AUDIT = {
    "nom_complet": "Nom complet",
    "username": "Identifiant",
    "email": "Adresse email",
    "role": "Rôle",
    "service": "Service",
    "actif": "Actif",
    "code": "Code",
    "nom": "Nom",
    "libelle": "Libellé",
    "ordre": "Ordre",
    "description": "Description",
    "entites_impliquees": "Entités impliquées",
    "impact_socio_economique": "Impact socio-économique",
    "baseline": "Baseline",
    "unite_mesure": "Unité de mesure",
    "cible_t1": "Cible T1",
    "cible_t2": "Cible T2",
    "cible_t3": "Cible T3",
    "cible_t4": "Cible T4",
    "montant_estime": "Montant estimé",
    "devise": "Devise",
    "financement_etat": "Financement État",
    "financement_ptf": "Financement PTF",
    "financement_autres": "Financement Autres",
    "direction": "Direction",
    "annee": "Année",
    "statut": "Statut",
    "courant": "Exercice courant",
    "cloture_le": "Clôturé le",
    "exercice_courant": "Exercice courant",
    "nouveau_courant": "Nouvel exercice courant",
    "mode": "Mode",
    "valeur": "Valeur",
    "cible_annuelle": "Cible annuelle",
    "trimestre": "Trimestre",
    "objectifs_globaux_crees": "Objectifs globaux créés",
    "objectifs_globaux_mis_a_jour": "Objectifs globaux mis à jour",
    "objectifs_specifiques_crees": "Objectifs spécifiques créés",
    "objectifs_specifiques_mis_a_jour": "Objectifs spécifiques mis à jour",
    "activites_creees": "Activités créées",
    "activites_mises_a_jour": "Activités mises à jour",
    "budgets_enregistres": "Budgets enregistrés",
    "indicateurs_crees": "Indicateurs créés",
    "indicateurs_mis_a_jour": "Indicateurs mis à jour",
    "nombre_indicateurs": "Nombre d'indicateurs",
    "valeurs_effacees": "Valeurs effacées",
    "cibles_modifiees": "Cibles modifiées",
    "realisations_ajustees": "Réalisations ajustées",
    "statuts_modifies": "Statuts mis à jour",
    "statuts_activite": "Statuts d'activité mis à jour",
}

CHAMPS_RESUME_SUIVI = {
    "nombre_indicateurs",
    "valeurs_effacees",
    "cibles_modifiees",
    "realisations_ajustees",
    "statuts_modifies",
    "statuts_activite",
}


def _entier(valeur, defaut=None):
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return defaut


def _date_filtre(valeur):
    try:
        return datetime.strptime(valeur, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _etat_utilisateur(utilisateur):
    return {
        "nom_complet": utilisateur.nom_complet,
        "username": utilisateur.username,
        "email": utilisateur.email,
        "role": utilisateur.get_role_display(),
        "service": str(utilisateur.service) if utilisateur.service else "",
        "actif": "Oui" if utilisateur.is_active else "Non",
    }


def _etat_direction(direction):
    return {
        "code": direction.code,
        "nom": direction.nom,
        "actif": "Oui" if direction.actif else "Non",
    }


def _etat_service(service):
    return {
        "code": service.code,
        "nom": service.nom,
        "direction": str(service.direction),
        "actif": "Oui" if service.actif else "Non",
    }


def _etat_exercice(exercice):
    return {
        "annee": exercice.annee,
        "statut": exercice.get_statut_display(),
        "courant": "Oui" if exercice.courant else "Non",
        "cloture_le": exercice.cloture_le.strftime("%d/%m/%Y %H:%M") if exercice.cloture_le else "",
    }


def _changements(avant, apres):
    cles = [cle for cle in apres if avant.get(cle) != apres.get(cle)]
    return (
        {cle: avant.get(cle) for cle in cles},
        {cle: apres.get(cle) for cle in cles},
    )


def _journaliser_modification(request, entite, entite_id, avant, apres):
    avant_modifie, apres_modifie = _changements(avant, apres)
    if avant_modifie:
        journaliser(request, "modification", entite, entite_id, avant=avant_modifie, apres=apres_modifie)


def _blocage_desactivation_compte(
    request, utilisateur, etait_actif=None, etait_admin=None
):
    """Vérifie les garde-fous avant de désactiver un compte.

    ``etait_actif`` et ``etait_admin`` permettent de raisonner sur l'état
    antérieur à la validation du formulaire, car celle-ci met à jour
    l'instance liée au formulaire.
    """
    if etait_actif is None:
        etait_actif = utilisateur.is_active
    if etait_admin is None:
        etait_admin = utilisateur.est_admin
    if not etait_actif:
        return None
    if utilisateur.pk == request.user.pk:
        return "Vous ne pouvez pas désactiver votre propre compte."
    if etait_admin:
        autres_admins = (
            User.objects.filter(is_active=True)
            .filter(Q(is_superuser=True) | Q(role=User.Role.ADMIN))
            .exclude(pk=utilisateur.pk)
        )
        if not autres_admins.exists():
            return "Impossible de désactiver le dernier administrateur actif."
    return None


def _contexte_confirmation(request, **extra):
    section = extra.get("section_admin", "comptes")
    contexte = {
        "fil_ariane": SECTIONS_ADMIN.get(section, "Administration"),
        "retour_url": reverse("administration:comptes"),
        "danger": False,
    }
    contexte.update(extra)
    return contexte


def _details_audit(log):
    avant = log.avant or {}
    apres = log.apres or {}
    cles = []
    for source in (avant, apres):
        for cle in source:
            if cle not in cles:
                cles.append(cle)

    details = []
    for cle in cles:
        libelle = CHAMPS_AUDIT.get(cle)
        if libelle is None:
            if "_" in cle or cle.islower():
                libelle = cle.replace("_", " ").capitalize()
            else:
                libelle = cle
        valeur_apres = apres[cle] if cle in apres else None
        if (
            log.entite == "plan"
            and cle == "mode"
            and isinstance(valeur_apres, str)
        ):
            valeur_apres = dict(ImportBatch.Mode.choices).get(
                valeur_apres, valeur_apres
            )
        detail = {
            "cle": cle,
            "champ": libelle,
            "avant": _valeur_audit(avant[cle]) if cle in avant else "—",
            "apres": _valeur_audit(valeur_apres) if cle in apres else "—",
            "a_avant": cle in avant,
            "a_apres": cle in apres,
        }
        if (
            log.entite == "plan"
            and detail["avant"] == "—"
            and detail["apres"] == "0"
        ):
            continue
        valeur_groupe = apres.get(cle) if cle in apres else avant.get(cle)
        if isinstance(valeur_groupe, dict):
            detail["groupe"] = [
                {
                    "libelle": str(groupe_cle),
                    "valeur": _valeur_audit(groupe_valeur),
                }
                for groupe_cle, groupe_valeur in valeur_groupe.items()
            ]
        details.append(detail)
    return details


def _valeur_audit(valeur):
    if valeur is None or valeur == "":
        return "—"
    if isinstance(valeur, bool):
        return "Oui" if valeur else "Non"
    if isinstance(valeur, (dict, list)):
        return json.dumps(valeur, ensure_ascii=False, indent=2)
    return str(valeur)


MOTIF_REALISATION = re.compile(
    r"^Réalisation\s+(?P<code>[A-Za-z0-9._-]+)\s+—\s+T(?P<trimestre>[1-4])$"
)
MOTIF_CIBLE = re.compile(r"^Cible annuelle\s+(?P<code>[A-Za-z0-9._-]+)$")


def _annee_trimestre(entite_id):
    try:
        annee, trimestre = (entite_id or "").split("-T")
        return int(annee), int(trimestre)
    except (AttributeError, TypeError, ValueError):
        return None, None


def _valeur_detail(details, *libelles):
    for detail in details:
        if detail["champ"] in libelles:
            for valeur in (detail["apres"], detail["avant"]):
                if valeur and valeur != "—":
                    return valeur
    return ""


def _trouver_indicateur(code, annee, service_id):
    if not annee:
        return None
    requete = Indicateur.objects.filter(
        code=code,
        activite__objectif_specifique__objectif_global__exercice__annee=annee,
    ).select_related("activite")
    if service_id:
        requete = requete.filter(
            activite__objectif_specifique__objectif_global__service_id=service_id
        )
    indicateurs = list(requete[:2])
    return indicateurs[0] if len(indicateurs) == 1 else None


def _libelle_champ_realisation(champ, annee, service_id, cache):
    correspondance = MOTIF_REALISATION.match(champ)
    if correspondance:
        code = correspondance.group("code")
        trimestre = correspondance.group("trimestre")
        cle = (code, annee, service_id)
        if cle not in cache:
            cache[cle] = _trouver_indicateur(code, annee, service_id)
        indicateur = cache[cle]
        if indicateur:
            return (
                f"{indicateur.activite.libelle} — "
                f"{indicateur.libelle} (T{trimestre})"
            )
        return f"Réalisation — T{trimestre}"

    correspondance = MOTIF_CIBLE.match(champ)
    if correspondance:
        code = correspondance.group("code")
        cle = (code, annee, service_id)
        if cle not in cache:
            cache[cle] = _trouver_indicateur(code, annee, service_id)
        indicateur = cache[cle]
        if indicateur:
            return f"Cible annuelle — {indicateur.libelle}"
        return "Cible annuelle"

    return champ


def _nettoyer_details_realisation(log, details, cache):
    if log.entite != "realisation":
        return
    annee, _ = _annee_trimestre(log.entite_id)
    service_id = log.utilisateur.service_id if log.utilisateur else None
    for detail in details:
        detail["champ"] = _libelle_champ_realisation(
            detail["champ"], annee, service_id, cache
        )


def _objet_plan(entite_id):
    identifiant = (entite_id or "").strip()
    code, _, annee = identifiant.rpartition("-")
    if not code:
        code, annee = identifiant, ""
    service = Service.objects.filter(code__iexact=code).first() if code else None
    nom = f" — {service.nom}" if service else ""
    if annee:
        return f"Import {annee}{nom}", ""
    return f"Import{nom}", ""


class _ResolveurAudit:
    """Retrouve les libellés métier des objets cités par le journal."""

    def __init__(self, logs):
        ids = {}
        for log in logs:
            if log.entite_id and log.entite_id.isdigit():
                ids.setdefault(log.entite, set()).add(int(log.entite_id))
        self.utilisateurs = User.objects.in_bulk(ids.get("utilisateur", set()))
        self.directions = Direction.objects.in_bulk(ids.get("direction", set()))
        self.services = Service.objects.select_related("direction").in_bulk(
            ids.get("service", set())
        )
        self.exercices = Exercice.objects.in_bulk(ids.get("exercice", set()))
        self.objectifs_globaux = ObjectifGlobal.objects.in_bulk(
            ids.get("objectif_global", set())
        )
        self.objectifs_specifiques = ObjectifSpecifique.objects.select_related(
            "objectif_global"
        ).in_bulk(ids.get("objectif_specifique", set()))
        self.activites = Activite.objects.in_bulk(
            ids.get("activite", set()) | ids.get("budget", set())
        )
        self.indicateurs = Indicateur.objects.select_related("activite").in_bulk(
            ids.get("indicateur", set())
        )

    def resoudre(self, log, details):
        return self._resoudre(log, details)

    def _resoudre(self, log, details):
        entite = log.entite
        identifiant = (log.entite_id or "").strip()
        pk = int(identifiant) if identifiant.isdigit() else None
        libelle_journal = _valeur_detail(
            details, "Libellé", "Nom", "Nom complet"
        )

        if entite == "utilisateur":
            utilisateur = self.utilisateurs.get(pk) if pk is not None else None
            libelle = libelle_journal
            if not libelle and utilisateur:
                libelle = utilisateur.nom_complet or utilisateur.username
            contexte = f"@{utilisateur.username}" if utilisateur else ""
            return libelle or "Compte", contexte

        if entite == "direction":
            direction = self.directions.get(pk) if pk is not None else None
            libelle = libelle_journal
            if not libelle and direction:
                libelle = direction.nom
            contexte = direction.code if direction else ""
            return libelle or "Direction", contexte

        if entite == "service":
            service = self.services.get(pk) if pk is not None else None
            libelle = libelle_journal
            if not libelle and service:
                libelle = service.nom
            contexte = (
                f"{service.direction.nom} · {service.code}" if service else ""
            )
            return libelle or "Service", contexte

        if entite == "exercice":
            exercice = self.exercices.get(pk) if pk is not None else None
            if exercice:
                return f"Exercice {exercice.annee}", exercice.get_statut_display()
            annee = _valeur_detail(details, "Année")
            return (f"Exercice {annee}" if annee else "Exercice"), ""

        if entite == "objectif_global":
            objectif = self.objectifs_globaux.get(pk) if pk is not None else None
            libelle = libelle_journal
            if not libelle and objectif:
                libelle = objectif.libelle
            return libelle or "Objectif global", ""

        if entite == "objectif_specifique":
            objectif = self.objectifs_specifiques.get(pk) if pk is not None else None
            libelle = libelle_journal
            if not libelle and objectif:
                libelle = objectif.libelle
            contexte = (
                f"Objectif global : {objectif.objectif_global.libelle}"
                if objectif
                else "Objectif spécifique"
            )
            return libelle or "Objectif spécifique", contexte

        if entite == "activite":
            activite = self.activites.get(pk) if pk is not None else None
            libelle = libelle_journal
            if not libelle and activite:
                libelle = activite.libelle
            return libelle or "Activité", ""

        if entite == "indicateur":
            indicateur = self.indicateurs.get(pk) if pk is not None else None
            libelle = libelle_journal
            if not libelle and indicateur:
                libelle = indicateur.libelle
            contexte = (
                f"Activité : {indicateur.activite.libelle}"
                if indicateur
                else "Indicateur"
            )
            return libelle or "Indicateur", contexte

        if entite == "budget":
            activite = self.activites.get(pk) if pk is not None else None
            libelle = libelle_journal
            if not libelle and activite:
                libelle = activite.libelle
            return libelle or "Budget", ""

        if entite == "realisation":
            annee, trimestre = _annee_trimestre(identifiant)
            if annee and trimestre:
                service = ""
                if log.utilisateur and log.utilisateur.service:
                    service = log.utilisateur.service.nom
                return f"Suivi du T{trimestre} {annee}", service
            return "Suivi de réalisations", ""

        if entite == "plan":
            return _objet_plan(identifiant)

        return ENTITES_AUDIT.get(entite, "Événement"), ""


def _mode_detail_audit(action):
    if action == "import":
        return "import"
    if action == "creation":
        return "creation"
    if action == "suppression":
        return "suppression"
    if action == "saisie":
        return "saisie"
    if action == "modification":
        return "modification"
    return "action"


PHRASES_ACTION = {
    ("desactivation", "utilisateur"): "Le compte a été désactivé.",
    ("desactivation", "direction"): "La direction a été désactivée.",
    ("desactivation", "service"): "Le service a été désactivé.",
    ("reactivation", "utilisateur"): "Le compte a été réactivé.",
    ("reactivation", "direction"): "La direction a été réactivée.",
    ("reactivation", "service"): "Le service a été réactivé.",
    ("cloture", "exercice"): "L'exercice a été clôturé.",
    ("reouverture", "exercice"): "L'exercice a été rouvert.",
    ("changement_annee", "exercice"): "L'année de l'exercice a été modifiée.",
    ("changement_courant", "exercice"): "L'exercice courant a été modifié.",
    ("reinitialisation_mot_de_passe", "utilisateur"): (
        "Le mot de passe a été réinitialisé."
    ),
}

PHRASES_SUPPRESSION = {
    "utilisateur": "Compte supprimé.",
    "direction": "Direction supprimée.",
    "service": "Service supprimé.",
    "exercice": "Exercice supprimé.",
    "objectif_global": "Objectif global supprimé.",
    "objectif_specifique": "Objectif spécifique supprimé.",
    "activite": "Activité supprimée.",
    "indicateur": "Indicateur supprimé.",
    "budget": "Budget supprimé.",
}

LIBELLES_IMPORT = {
    "objectifs_globaux_crees": (
        "objectif global",
        "objectifs globaux",
        "créé",
        "créés",
    ),
    "objectifs_globaux_mis_a_jour": (
        "objectif global",
        "objectifs globaux",
        "mis à jour",
        "mis à jour",
    ),
    "objectifs_specifiques_crees": (
        "objectif spécifique",
        "objectifs spécifiques",
        "créé",
        "créés",
    ),
    "objectifs_specifiques_mis_a_jour": (
        "objectif spécifique",
        "objectifs spécifiques",
        "mis à jour",
        "mis à jour",
    ),
    "activites_creees": ("activité", "activités", "créée", "créées"),
    "activites_mises_a_jour": (
        "activité",
        "activités",
        "mise à jour",
        "mises à jour",
    ),
    "indicateurs_crees": ("indicateur", "indicateurs", "créé", "créés"),
    "indicateurs_mis_a_jour": (
        "indicateur",
        "indicateurs",
        "mis à jour",
        "mis à jour",
    ),
    "budgets_enregistres": ("budget", "budgets", "enregistré", "enregistrés"),
}


def _phrase_action(log):
    phrase = PHRASES_ACTION.get((log.action, log.entite))
    if phrase:
        return phrase
    return f"{ACTIONS_AUDIT.get(log.action, 'Action')} effectuée."


def _phrase_suppression(log):
    return PHRASES_SUPPRESSION.get(log.entite, "Élément supprimé.")


def _resume_import(log):
    apres = log.apres or {}
    morceaux = []
    for cle, libelles in LIBELLES_IMPORT.items():
        singulier, pluriel, verbe_singulier, verbe_pluriel = libelles
        try:
            nombre = int(apres.get(cle) or 0)
        except (TypeError, ValueError):
            continue
        if nombre <= 0:
            continue
        nom = singulier if nombre == 1 else pluriel
        verbe = verbe_singulier if nombre == 1 else verbe_pluriel
        morceaux.append(f"{nombre} {nom} {verbe}")

    mode = apres.get("mode")
    libelle_mode = dict(ImportBatch.Mode.choices).get(mode)
    prefixe = (
        f"Import terminé en mode « {libelle_mode} »"
        if libelle_mode
        else "Import terminé"
    )
    if not morceaux:
        return f"{prefixe}."
    contenu = ", ".join(morceaux[:-1])
    if contenu:
        contenu += " et "
    contenu += morceaux[-1]
    return f"{prefixe} : {contenu}."


def _querystring_sans_page(request):
    parametres = request.GET.copy()
    parametres.pop("page", None)
    return parametres.urlencode()


# ---------------------------------------------------------------------------
# Comptes et accès
# ---------------------------------------------------------------------------


@admin_requis
def comptes(request):
    recherche = (request.GET.get("q") or "").strip()
    role = request.GET.get("role") or ""
    service_id = _entier(request.GET.get("service"))
    statut = request.GET.get("statut") or ""

    utilisateurs = User.objects.select_related("service", "service__direction").order_by(
        "nom_complet", "username"
    )
    if recherche:
        utilisateurs = utilisateurs.filter(
            Q(nom_complet__icontains=recherche)
            | Q(username__icontains=recherche)
            | Q(email__icontains=recherche)
        )
    if role in dict(User.Role.choices):
        utilisateurs = utilisateurs.filter(role=role)
    if service_id:
        utilisateurs = utilisateurs.filter(service_id=service_id)
    if statut == "actif":
        utilisateurs = utilisateurs.filter(is_active=True)
    elif statut == "inactif":
        utilisateurs = utilisateurs.filter(is_active=False)

    return render(
        request,
        "administration/comptes/liste.html",
        {
            "section_admin": "comptes",
            "utilisateurs": utilisateurs,
            "services": Service.objects.select_related("direction").order_by("code"),
            "roles": User.Role.choices,
            "recherche": recherche,
            "role_selectionne": role,
            "service_selectionne": service_id,
            "statut_selectionne": statut,
        },
    )


@admin_requis
def compte_create(request):
    form = CompteForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        utilisateur = form.save()
        journaliser(
            request,
            "creation",
            "utilisateur",
            utilisateur.pk,
            apres=_etat_utilisateur(utilisateur),
        )
        messages.success(request, f"Le compte « {utilisateur} » a été créé.")
        return redirect("administration:comptes")
    return render(
        request,
        "administration/comptes/form.html",
        {
            "section_admin": "comptes",
            "form": form,
            "titre": "Nouveau compte",
            "sous_titre": "Créez un compte, attribuez un rôle et, si nécessaire, un service.",
            "retour_url": reverse("administration:comptes"),
        },
    )


@admin_requis
def compte_update(request, pk):
    utilisateur = get_object_or_404(User, pk=pk)
    avant = _etat_utilisateur(utilisateur)
    etait_actif = utilisateur.is_active
    etait_admin = utilisateur.est_admin
    form = CompteForm(request.POST if request.method == "POST" else None, instance=utilisateur)

    if request.method == "POST" and form.is_valid():
        blocage = None
        if etait_actif and not form.cleaned_data.get("is_active"):
            blocage = _blocage_desactivation_compte(
                request, utilisateur, etait_actif=etait_actif, etait_admin=etait_admin
            )
        if blocage:
            form.add_error("is_active", blocage)
        else:
            utilisateur = form.save()
            apres = _etat_utilisateur(utilisateur)
            if etait_actif != utilisateur.is_active:
                action = "reactivation" if utilisateur.is_active else "desactivation"
                journaliser(
                    request,
                    action,
                    "utilisateur",
                    utilisateur.pk,
                    avant={"actif": "Oui" if etait_actif else "Non"},
                    apres={"actif": "Oui" if utilisateur.is_active else "Non"},
                )
                avant.pop("actif", None)
                apres.pop("actif", None)
            _journaliser_modification(request, "utilisateur", utilisateur.pk, avant, apres)
            messages.success(request, f"Le compte « {utilisateur} » a été modifié.")
            return redirect("administration:comptes")

    return render(
        request,
        "administration/comptes/form.html",
        {
            "section_admin": "comptes",
            "form": form,
            "titre": "Modifier le compte",
            "sous_titre": str(utilisateur),
            "utilisateur": utilisateur,
            "retour_url": reverse("administration:comptes"),
        },
    )


@admin_requis
def compte_mot_de_passe(request, pk):
    utilisateur = get_object_or_404(User, pk=pk)
    form = MotDePasseForm(request.POST if request.method == "POST" else None, utilisateur=utilisateur)
    mot_de_passe = None

    if request.method == "POST" and form.is_valid():
        mot_de_passe = form.cleaned_data["mot_de_passe"]
        utilisateur.set_password(mot_de_passe)
        utilisateur.save(update_fields=["password"])
        journaliser(
            request,
            "reinitialisation_mot_de_passe",
            "utilisateur",
            utilisateur.pk,
            apres={"username": utilisateur.username},
        )
        form = None
        messages.success(
            request,
            f"Le mot de passe de « {utilisateur} » a été réinitialisé. Communiquez-le maintenant.",
        )

    return render(
        request,
        "administration/comptes/mot_de_passe.html",
        {
            "section_admin": "comptes",
            "form": form,
            "utilisateur": utilisateur,
            "mot_de_passe": mot_de_passe,
            "retour_url": reverse("administration:comptes"),
        },
    )


@admin_requis
def compte_desactiver(request, pk):
    utilisateur = get_object_or_404(User, pk=pk)
    if not utilisateur.is_active:
        messages.info(request, f"Le compte « {utilisateur} » est déjà désactivé.")
        return redirect("administration:comptes")
    blocage = _blocage_desactivation_compte(request, utilisateur)
    if blocage:
        messages.error(request, blocage)
        return redirect("administration:comptes")

    if request.method == "POST":
        avant = _etat_utilisateur(utilisateur)
        utilisateur.is_active = False
        utilisateur.save(update_fields=["is_active"])
        apres = _etat_utilisateur(utilisateur)
        journaliser(request, "desactivation", "utilisateur", utilisateur.pk, avant=avant, apres=apres)
        messages.success(request, f"Le compte « {utilisateur} » a été désactivé.")
        return redirect("administration:comptes")

    return render(
        request,
        "administration/confirmation.html",
        _contexte_confirmation(
            request,
            section_admin="comptes",
            titre="Désactiver ce compte ?",
            message=(
                "Le compte ne pourra plus se connecter. Son historique, ses imports et "
                "ses actions dans le journal d'audit sont conservés."
            ),
            objet=str(utilisateur),
            details=[
                {"label": "Identifiant", "valeur": utilisateur.username},
                {"label": "Rôle", "valeur": utilisateur.get_role_display()},
                {"label": "Service", "valeur": str(utilisateur.service) if utilisateur.service else "Aucun"},
            ],
            action_label="Désactiver le compte",
            retour_url=reverse("administration:comptes"),
        ),
    )


@admin_requis
@require_POST
def compte_reactiver(request, pk):
    utilisateur = get_object_or_404(User, pk=pk)
    if not utilisateur.is_active:
        avant = _etat_utilisateur(utilisateur)
        utilisateur.is_active = True
        utilisateur.save(update_fields=["is_active"])
        apres = _etat_utilisateur(utilisateur)
        journaliser(request, "reactivation", "utilisateur", utilisateur.pk, avant=avant, apres=apres)
        messages.success(request, f"Le compte « {utilisateur} » a été réactivé.")
    return redirect("administration:comptes")


# ---------------------------------------------------------------------------
# Structure
# ---------------------------------------------------------------------------


@admin_requis
def structure(request):
    recherche = (request.GET.get("q") or "").strip()
    statut = request.GET.get("statut") or ""
    exercice_courant = Exercice.objects.filter(courant=True).first()

    services = (
        Service.objects.select_related("direction")
        .annotate(
            nb_utilisateurs=Count("utilisateurs", distinct=True),
            nb_objectifs=Count("objectifs_globaux", distinct=True),
            nb_imports=Count("imports", distinct=True),
        )
        .order_by("code")
    )
    if exercice_courant:
        services = services.annotate(
            nb_plans=Count(
                "objectifs_globaux",
                filter=Q(objectifs_globaux__exercice=exercice_courant),
                distinct=True,
            )
        )
    else:
        services = services.annotate(nb_plans=Value(0, output_field=IntegerField()))

    chefs = User.objects.filter(role=User.Role.CHEF_SERVICE).select_related("service")
    services = services.prefetch_related(
        Prefetch("utilisateurs", queryset=chefs, to_attr="chefs")
    )

    directions = (
        Direction.objects.annotate(
            nb_services=Count("services", distinct=True),
            nb_services_actifs=Count(
                "services", filter=Q(services__actif=True), distinct=True
            ),
        )
        .prefetch_related(Prefetch("services", queryset=services))
        .order_by("code")
    )
    if recherche:
        directions = directions.filter(
            Q(code__icontains=recherche)
            | Q(nom__icontains=recherche)
            | Q(services__code__icontains=recherche)
            | Q(services__nom__icontains=recherche)
        ).distinct()
    if statut == "actif":
        directions = directions.filter(actif=True)
    elif statut == "inactif":
        directions = directions.filter(actif=False)

    directions = list(directions)
    for direction in directions:
        direction.peut_desactiver = direction.nb_services_actifs == 0
        direction.peut_supprimer = direction.nb_services == 0
        for service in direction.services.all():
            service.chef = service.chefs[0] if service.chefs else None
            service.chef_actif = bool(service.chef and service.chef.is_active)
            service.peut_desactiver = not service.chef_actif
            service.peut_supprimer = (
                service.nb_utilisateurs == 0
                and service.nb_objectifs == 0
                and service.nb_imports == 0
            )

    return render(
        request,
        "administration/structure/index.html",
        {
            "section_admin": "structure",
            "directions": directions,
            "exercice_courant": exercice_courant,
            "recherche": recherche,
            "statut_selectionne": statut,
        },
    )


@admin_requis
def direction_create(request):
    form = DirectionForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        direction = form.save()
        journaliser(
            request, "creation", "direction", direction.pk, apres=_etat_direction(direction)
        )
        messages.success(request, f"La direction « {direction} » a été créée.")
        return redirect("administration:structure")
    return render(
        request,
        "administration/structure/form.html",
        {
            "section_admin": "structure",
            "form": form,
            "titre": "Nouvelle direction",
            "sous_titre": "Une direction regroupe plusieurs services.",
            "type_objet": "direction",
            "retour_url": reverse("administration:structure"),
        },
    )


@admin_requis
def direction_update(request, pk):
    direction = get_object_or_404(Direction, pk=pk)
    avant = _etat_direction(direction)
    form = DirectionForm(request.POST if request.method == "POST" else None, instance=direction)
    if request.method == "POST" and form.is_valid():
        direction = form.save()
        apres = _etat_direction(direction)
        _journaliser_modification(request, "direction", direction.pk, avant, apres)
        messages.success(request, f"La direction « {direction} » a été modifiée.")
        return redirect("administration:structure")
    return render(
        request,
        "administration/structure/form.html",
        {
            "section_admin": "structure",
            "form": form,
            "titre": "Modifier la direction",
            "sous_titre": str(direction),
            "type_objet": "direction",
            "retour_url": reverse("administration:structure"),
        },
    )


@admin_requis
def direction_desactiver(request, pk):
    direction = get_object_or_404(Direction, pk=pk)
    if not direction.actif:
        messages.info(request, f"La direction « {direction} » est déjà inactive.")
        return redirect("administration:structure")

    nb_actifs = direction.services.filter(actif=True).count()
    if nb_actifs:
        messages.error(
            request,
            f"Impossible de désactiver « {direction} » : {nb_actifs} service(s) actif(s) "
            "y sont encore rattachés.",
        )
        return redirect("administration:structure")

    if request.method == "POST":
        avant = _etat_direction(direction)
        direction.actif = False
        direction.save(update_fields=["actif"])
        apres = _etat_direction(direction)
        journaliser(request, "desactivation", "direction", direction.pk, avant=avant, apres=apres)
        messages.success(request, f"La direction « {direction} » a été désactivée.")
        return redirect("administration:structure")

    return render(
        request,
        "administration/confirmation.html",
        _contexte_confirmation(
            request,
            section_admin="structure",
            titre="Désactiver cette direction ?",
            message=(
                "La direction sera masquée des listes actives. Elle ne contient aucun service actif."
            ),
            objet=str(direction),
            details=[
                {"label": "Services", "valeur": direction.services.count()},
                {"label": "Services actifs", "valeur": nb_actifs},
            ],
            action_label="Désactiver la direction",
            retour_url=reverse("administration:structure"),
        ),
    )


@admin_requis
@require_POST
def direction_reactiver(request, pk):
    direction = get_object_or_404(Direction, pk=pk)
    if not direction.actif:
        avant = _etat_direction(direction)
        direction.actif = True
        direction.save(update_fields=["actif"])
        apres = _etat_direction(direction)
        journaliser(request, "reactivation", "direction", direction.pk, avant=avant, apres=apres)
        messages.success(request, f"La direction « {direction} » a été réactivée.")
    return redirect("administration:structure")


@admin_requis
def direction_supprimer(request, pk):
    direction = get_object_or_404(Direction, pk=pk)
    nb_services = direction.services.count()
    if nb_services:
        messages.error(
            request,
            f"Impossible de supprimer « {direction} » : {nb_services} service(s) y sont rattachés. "
            "Désactivez-la plutôt.",
        )
        return redirect("administration:structure")

    if request.method == "POST":
        avant = _etat_direction(direction)
        try:
            direction.delete()
        except ProtectedError:
            messages.error(
                request,
                "Cette direction est encore utilisée et ne peut pas être supprimée.",
            )
        else:
            journaliser(request, "suppression", "direction", pk, avant=avant)
            messages.success(request, f"La direction « {avant['code']} » a été supprimée.")
        return redirect("administration:structure")

    return render(
        request,
        "administration/confirmation.html",
        _contexte_confirmation(
            request,
            section_admin="structure",
            titre="Supprimer cette direction ?",
            message="La direction ne contient aucun service. Cette action est définitive.",
            objet=str(direction),
            details=[{"label": "Services", "valeur": nb_services}],
            action_label="Supprimer définitivement",
            danger=True,
            retour_url=reverse("administration:structure"),
        ),
    )


@admin_requis
def service_create(request):
    direction_id = _entier(request.GET.get("direction"))
    initial = {}
    if direction_id:
        initial["direction"] = get_object_or_404(Direction, pk=direction_id)

    form = ServiceForm(request.POST if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and form.is_valid():
        service = form.save()
        journaliser(request, "creation", "service", service.pk, apres=_etat_service(service))
        messages.success(request, f"Le service « {service} » a été créé.")
        return redirect("administration:structure")
    return render(
        request,
        "administration/structure/form.html",
        {
            "section_admin": "structure",
            "form": form,
            "titre": "Nouveau service",
            "sous_titre": "Le service sera rattaché à une direction.",
            "type_objet": "service",
            "retour_url": reverse("administration:structure"),
        },
    )


@admin_requis
def service_update(request, pk):
    service = get_object_or_404(Service, pk=pk)
    avant = _etat_service(service)
    form = ServiceForm(request.POST if request.method == "POST" else None, instance=service)
    if request.method == "POST" and form.is_valid():
        service = form.save()
        apres = _etat_service(service)
        _journaliser_modification(request, "service", service.pk, avant, apres)
        messages.success(request, f"Le service « {service} » a été modifié.")
        return redirect("administration:structure")
    return render(
        request,
        "administration/structure/form.html",
        {
            "section_admin": "structure",
            "form": form,
            "titre": "Modifier le service",
            "sous_titre": str(service),
            "type_objet": "service",
            "retour_url": reverse("administration:structure"),
        },
    )


@admin_requis
def service_desactiver(request, pk):
    service = get_object_or_404(Service, pk=pk)
    if not service.actif:
        messages.info(request, f"Le service « {service} » est déjà inactif.")
        return redirect("administration:structure")

    chef_actif = service.utilisateurs.filter(
        role=User.Role.CHEF_SERVICE, is_active=True
    ).first()
    if chef_actif:
        messages.error(
            request,
            f"Impossible de désactiver « {service} » : le chef de service actif "
            f"« {chef_actif} » y est rattaché. Désactivez d'abord son compte.",
        )
        return redirect("administration:structure")

    if request.method == "POST":
        avant = _etat_service(service)
        service.actif = False
        service.save(update_fields=["actif"])
        apres = _etat_service(service)
        journaliser(request, "desactivation", "service", service.pk, avant=avant, apres=apres)
        messages.success(request, f"Le service « {service} » a été désactivé.")
        return redirect("administration:structure")

    return render(
        request,
        "administration/confirmation.html",
        _contexte_confirmation(
            request,
            section_admin="structure",
            titre="Désactiver ce service ?",
            message=(
                "Le service sera masqué des listes actives. Aucun chef de service actif "
                "n'y est rattaché."
            ),
            objet=str(service),
            details=[
                {"label": "Direction", "valeur": str(service.direction)},
                {"label": "Plans", "valeur": service.objectifs_globaux.count()},
                {"label": "Imports", "valeur": service.imports.count()},
            ],
            action_label="Désactiver le service",
            retour_url=reverse("administration:structure"),
        ),
    )


@admin_requis
@require_POST
def service_reactiver(request, pk):
    service = get_object_or_404(Service, pk=pk)
    if not service.actif:
        avant = _etat_service(service)
        service.actif = True
        service.save(update_fields=["actif"])
        apres = _etat_service(service)
        journaliser(request, "reactivation", "service", service.pk, avant=avant, apres=apres)
        messages.success(request, f"Le service « {service} » a été réactivé.")
    return redirect("administration:structure")


@admin_requis
def service_supprimer(request, pk):
    service = get_object_or_404(Service, pk=pk)
    nb_utilisateurs = service.utilisateurs.count()
    nb_objectifs = service.objectifs_globaux.count()
    nb_imports = service.imports.count()
    dependants = nb_utilisateurs + nb_objectifs + nb_imports

    if dependants:
        messages.error(
            request,
            f"Impossible de supprimer « {service} » : {nb_utilisateurs} compte(s), "
            f"{nb_objectifs} objectif(s) global(aux) et {nb_imports} import(s) y sont rattachés. "
            "Désactivez-le plutôt.",
        )
        return redirect("administration:structure")

    if request.method == "POST":
        avant = _etat_service(service)
        try:
            service.delete()
        except ProtectedError:
            messages.error(
                request,
                "Ce service est encore utilisé et ne peut pas être supprimé.",
            )
        else:
            journaliser(request, "suppression", "service", pk, avant=avant)
            messages.success(request, f"Le service « {avant['code']} » a été supprimé.")
        return redirect("administration:structure")

    return render(
        request,
        "administration/confirmation.html",
        _contexte_confirmation(
            request,
            section_admin="structure",
            titre="Supprimer ce service ?",
            message="Le service n'a aucun compte, plan ou import rattaché. Cette action est définitive.",
            objet=str(service),
            details=[
                {"label": "Direction", "valeur": str(service.direction)},
                {"label": "Comptes", "valeur": nb_utilisateurs},
                {"label": "Objectifs globaux", "valeur": nb_objectifs},
                {"label": "Imports", "valeur": nb_imports},
            ],
            action_label="Supprimer définitivement",
            danger=True,
            retour_url=reverse("administration:structure"),
        ),
    )


# ---------------------------------------------------------------------------
# Exercices
# ---------------------------------------------------------------------------


@admin_requis
def exercices(request):
    statut = request.GET.get("statut") or ""
    courant = request.GET.get("courant") or ""

    liste = Exercice.objects.annotate(
        nb_plans=Count("objectifs_globaux", distinct=True),
        nb_activites=Count(
            "objectifs_globaux__objectifs_specifiques__activites", distinct=True
        ),
        nb_imports=Count("imports", distinct=True),
    ).order_by("-annee")
    if statut in dict(Exercice.Statut.choices):
        liste = liste.filter(statut=statut)
    if courant == "oui":
        liste = liste.filter(courant=True)
    elif courant == "non":
        liste = liste.filter(courant=False)

    return render(
        request,
        "administration/exercices/liste.html",
        {
            "section_admin": "exercices",
            "exercices": liste,
            "statuts": Exercice.Statut.choices,
            "statut_selectionne": statut,
            "courant_selectionne": courant,
        },
    )


@admin_requis
def exercice_create(request):
    form = ExerciceForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        exercice = form.save(commit=False)
        exercice.courant = form.cleaned_data.get("courant", False)
        exercice.save()
        journaliser(
            request, "creation", "exercice", exercice.pk, apres=_etat_exercice(exercice)
        )
        messages.success(request, f"L'exercice {exercice.annee} a été créé.")
        return redirect("administration:exercices")
    return render(
        request,
        "administration/exercices/form.html",
        {
            "section_admin": "exercices",
            "form": form,
            "titre": "Nouvel exercice",
            "sous_titre": "Créez l'année de planification et, si nécessaire, définissez-la comme courante.",
            "retour_url": reverse("administration:exercices"),
        },
    )


@admin_requis
def exercice_courant(request, pk):
    exercice = get_object_or_404(Exercice, pk=pk)
    if exercice.est_cloture:
        messages.error(request, "Un exercice clôturé ne peut pas devenir l'exercice courant.")
        return redirect("administration:exercices")
    if exercice.courant:
        messages.info(request, f"L'exercice {exercice.annee} est déjà l'exercice courant.")
        return redirect("administration:exercices")

    ancien = Exercice.objects.filter(courant=True).exclude(pk=exercice.pk).first()

    if request.method == "POST":
        exercice.courant = True
        exercice.save()
        journaliser(
            request,
            "changement_courant",
            "exercice",
            exercice.pk,
            avant={"exercice_courant": ancien.annee if ancien else ""},
            apres={"exercice_courant": exercice.annee},
        )
        messages.success(request, f"L'exercice {exercice.annee} est désormais l'exercice courant.")
        return redirect("administration:exercices")

    return render(
        request,
        "administration/confirmation.html",
        _contexte_confirmation(
            request,
            section_admin="exercices",
            titre="Définir cet exercice comme courant ?",
            message=(
                "L'exercice courant est présélectionné sur le tableau de bord, le plan et le suivi."
            ),
            objet=f"Exercice {exercice.annee}",
            details=[
                {"label": "Ancien exercice courant", "valeur": ancien.annee if ancien else "Aucun"},
                {"label": "Nouvel exercice courant", "valeur": exercice.annee},
            ],
            action_label="Définir comme courant",
            retour_url=reverse("administration:exercices"),
        ),
    )


@admin_requis
def exercice_cloturer(request, pk):
    exercice = get_object_or_404(Exercice, pk=pk)
    if exercice.est_cloture:
        messages.info(request, f"L'exercice {exercice.annee} est déjà clôturé.")
        return redirect("administration:exercices")

    nb_plans = exercice.objectifs_globaux.count()
    nb_activites = Activite.objects.filter(
        objectif_specifique__objectif_global__exercice=exercice
    ).count()
    nb_realisations = Realisation.objects.filter(
        indicateur__activite__objectif_specifique__objectif_global__exercice=exercice
    ).count()
    etait_courant = exercice.courant
    form = ClotureExerciceForm(request.POST if request.method == "POST" else None, exercice=exercice) if etait_courant else None

    if request.method == "POST":
        if form is None or form.is_valid():
            avant = _etat_exercice(exercice)
            exercice.statut = Exercice.Statut.CLOTURE
            exercice.cloture_le = timezone.now()
            exercice.courant = False
            exercice.save()

            nouveau_courant = None
            if etait_courant and form is not None:
                nouveau_courant = form.cleaned_data.get("nouveau_courant")
                if nouveau_courant:
                    nouveau_courant.courant = True
                    nouveau_courant.save()

            apres = _etat_exercice(exercice)
            apres["nouveau_courant"] = nouveau_courant.annee if nouveau_courant else ""
            journaliser(request, "cloture", "exercice", exercice.pk, avant=avant, apres=apres)
            message = f"L'exercice {exercice.annee} a été clôturé."
            if nouveau_courant:
                message += f" L'exercice courant est désormais {nouveau_courant.annee}."
            elif etait_courant:
                message += " Aucun exercice n'est courant."
            messages.success(request, message)
            return redirect("administration:exercices")

    return render(
        request,
        "administration/confirmation.html",
        _contexte_confirmation(
            request,
            section_admin="exercices",
            titre="Clôturer cet exercice ?",
            message=(
                "Les chefs de service ne pourront plus saisir ni corriger le plan et les "
                "réalisations de cet exercice. La clôture peut être annulée par une réouverture."
            ),
            objet=f"Exercice {exercice.annee}",
            details=[
                {"label": "Plans (objectifs globaux)", "valeur": nb_plans},
                {"label": "Activités", "valeur": nb_activites},
                {"label": "Réalisations", "valeur": nb_realisations},
                {"label": "Exercice courant", "valeur": "Oui" if etait_courant else "Non"},
            ],
            avertissement=(
                "Cet exercice est l'exercice courant : choisissez un autre exercice courant "
                "ou confirmez qu'aucun exercice ne sera courant."
                if etait_courant
                else ""
            ),
            form=form,
            action_label="Clôturer l'exercice",
            retour_url=reverse("administration:exercices"),
        ),
    )


@admin_requis
def exercice_reouvrir(request, pk):
    exercice = get_object_or_404(Exercice, pk=pk)
    if not exercice.est_cloture:
        messages.info(request, f"L'exercice {exercice.annee} est déjà ouvert.")
        return redirect("administration:exercices")

    if request.method == "POST":
        avant = _etat_exercice(exercice)
        exercice.statut = Exercice.Statut.OUVERT
        exercice.cloture_le = None
        exercice.save()
        apres = _etat_exercice(exercice)
        journaliser(request, "reouverture", "exercice", exercice.pk, avant=avant, apres=apres)
        messages.success(request, f"L'exercice {exercice.annee} a été réouvert.")
        return redirect("administration:exercices")

    return render(
        request,
        "administration/confirmation.html",
        _contexte_confirmation(
            request,
            section_admin="exercices",
            titre="Réouvrir cet exercice ?",
            message=(
                "Les chefs de service pourront de nouveau saisir le plan et les réalisations "
                "de cet exercice."
            ),
            objet=f"Exercice {exercice.annee}",
            details=[
                {"label": "Statut actuel", "valeur": exercice.get_statut_display()},
                {"label": "Clôturé le", "valeur": exercice.cloture_le.strftime("%d/%m/%Y %H:%M") if exercice.cloture_le else "—"},
                {"label": "Plans", "valeur": exercice.objectifs_globaux.count()},
            ],
            action_label="Réouvrir l'exercice",
            retour_url=reverse("administration:exercices"),
        ),
    )


@admin_requis
def exercice_supprimer(request, pk):
    exercice = get_object_or_404(Exercice, pk=pk)
    nb_plans = exercice.objectifs_globaux.count()
    nb_os = ObjectifSpecifique.objects.filter(objectif_global__exercice=exercice).count()
    nb_activites = Activite.objects.filter(
        objectif_specifique__objectif_global__exercice=exercice
    ).count()
    nb_indicateurs = Indicateur.objects.filter(
        activite__objectif_specifique__objectif_global__exercice=exercice
    ).count()
    nb_realisations = Realisation.objects.filter(
        indicateur__activite__objectif_specifique__objectif_global__exercice=exercice
    ).count()
    nb_imports = exercice.imports.count()

    if nb_imports:
        if request.method == "POST":
            messages.error(
                request,
                f"Impossible de supprimer l'exercice {exercice.annee} : {nb_imports} import(s) "
                "y sont rattachés. Supprimez ou conservez ces imports avant de réessayer.",
            )
            return redirect("administration:exercices")
        return render(
            request,
            "administration/confirmation.html",
            _contexte_confirmation(
                request,
                section_admin="exercices",
                titre="Suppression impossible",
                message=(
                    f"L'exercice {exercice.annee} est référencé par {nb_imports} import(s). "
                    "La suppression est bloquée pour préserver l'historique."
                ),
                objet=f"Exercice {exercice.annee}",
                details=[
                    {"label": "Imports rattachés", "valeur": nb_imports},
                    {"label": "Plans", "valeur": nb_plans},
                    {"label": "Activités", "valeur": nb_activites},
                ],
                action_label=None,
                retour_url=reverse("administration:exercices"),
            ),
        )

    form = SuppressionExerciceForm(request.POST if request.method == "POST" else None, exercice=exercice)
    if request.method == "POST" and form.is_valid():
        avant = _etat_exercice(exercice)
        try:
            exercice.delete()
        except ProtectedError:
            messages.error(
                request,
                "Cet exercice est encore utilisé et ne peut pas être supprimé.",
            )
        else:
            journaliser(request, "suppression", "exercice", pk, avant=avant)
            messages.success(request, f"L'exercice {avant['annee']} a été supprimé.")
        return redirect("administration:exercices")

    return render(
        request,
        "administration/confirmation.html",
        _contexte_confirmation(
            request,
            section_admin="exercices",
            titre="Supprimer cet exercice ?",
            message=(
                "Cette action supprime définitivement le plan, les objectifs, les activités, "
                "les indicateurs, les budgets et les réalisations de cet exercice."
            ),
            objet=f"Exercice {exercice.annee}",
            details=[
                {"label": "Plans (objectifs globaux)", "valeur": nb_plans},
                {"label": "Objectifs spécifiques", "valeur": nb_os},
                {"label": "Activités", "valeur": nb_activites},
                {"label": "Indicateurs", "valeur": nb_indicateurs},
                {"label": "Réalisations", "valeur": nb_realisations},
            ],
            avertissement=(
                "Exportez le plan avant de supprimer. La saisie de l'année est obligatoire "
                "pour confirmer cette action irréversible."
            ),
            form=form,
            action_label="Supprimer définitivement",
            danger=True,
            retour_url=reverse("administration:exercices"),
        ),
    )


# ---------------------------------------------------------------------------
# Journal d'audit
# ---------------------------------------------------------------------------


@admin_requis
def journal(request):
    utilisateur_id = _entier(request.GET.get("utilisateur"))
    action = request.GET.get("action") or ""
    entite = request.GET.get("entite") or ""
    debut = _date_filtre(request.GET.get("debut"))
    fin = _date_filtre(request.GET.get("fin"))

    entrees = AuditLog.objects.select_related(
        "utilisateur", "utilisateur__service"
    ).order_by("-horodatage")
    if utilisateur_id:
        entrees = entrees.filter(utilisateur_id=utilisateur_id)
    if action in ACTIONS_AUDIT:
        entrees = entrees.filter(action=action)
    if entite in ENTITES_AUDIT:
        entrees = entrees.filter(entite=entite)
    if debut:
        entrees = entrees.filter(horodatage__date__gte=debut)
    if fin:
        entrees = entrees.filter(horodatage__date__lte=fin)

    paginator = Paginator(entrees, 50)
    page = paginator.get_page(request.GET.get("page"))
    logs = list(page.object_list)
    resolveur = _ResolveurAudit(logs)
    cache_indicateurs = {}
    lignes = []
    for log in logs:
        details = _details_audit(log)
        _nettoyer_details_realisation(log, details, cache_indicateurs)
        objet, contexte = resolveur.resoudre(log, details)
        mode_detail = _mode_detail_audit(log.action)
        phrase_action = ""
        resume_import = ""
        if mode_detail == "suppression":
            phrase_action = _phrase_suppression(log)
        elif mode_detail == "action":
            phrase_action = _phrase_action(log)
        elif mode_detail == "import":
            resume_import = _resume_import(log)
        if mode_detail in {"creation", "import"}:
            details = [detail for detail in details if detail["apres"] != "—"]
        elif mode_detail == "suppression":
            details = [detail for detail in details if detail["avant"] != "—"]
        else:
            details = [
                detail
                for detail in details
                if not (
                    detail["a_avant"]
                    and detail["a_apres"]
                    and detail["avant"] == detail["apres"]
                )
                and not (
                    detail["avant"] == "—" and detail["apres"] == "—"
                )
            ]
        if mode_detail == "saisie":
            details = [
                detail
                for detail in details
                if detail.get("groupe")
                or detail["cle"] not in CHAMPS_RESUME_SUIVI
            ]
        lignes.append(
            {
                "log": log,
                "details": details,
                "a_detail": bool(details)
                or mode_detail in {"suppression", "import", "action"},
                "objet": objet,
                "contexte": contexte,
                "mode_detail": mode_detail,
                "phrase_action": phrase_action,
                "resume_import": resume_import,
                "action_libelle": ACTIONS_AUDIT.get(log.action, log.action),
                "entite_libelle": ENTITES_AUDIT.get(log.entite, log.entite),
                "utilisateur_nom": (
                    (log.utilisateur.nom_complet or log.utilisateur.username)
                    if log.utilisateur
                    else "Système"
                ),
            }
        )

    return render(
        request,
        "administration/journal/liste.html",
        {
            "section_admin": "journal",
            "page": page,
            "lignes": lignes,
            "utilisateurs": User.objects.order_by("nom_complet", "username"),
            "actions": list(ACTIONS_AUDIT.items()),
            "entites": list(ENTITES_AUDIT.items()),
            "utilisateur_selectionne": utilisateur_id,
            "action_selectionnee": action,
            "entite_selectionnee": entite,
            "debut": request.GET.get("debut") or "",
            "fin": request.GET.get("fin") or "",
            "querystring": _querystring_sans_page(request),
        },
    )


# ---------------------------------------------------------------------------
# Imports (lecture seule)
# ---------------------------------------------------------------------------


@admin_requis
def imports_admin(request):
    service_id = _entier(request.GET.get("service"))
    exercice_id = _entier(request.GET.get("exercice"))
    mode = request.GET.get("mode") or ""
    statut = request.GET.get("statut") or ""

    lots = ImportBatch.objects.select_related("service", "exercice", "cree_par").order_by(
        "-cree_le"
    )
    if service_id:
        lots = lots.filter(service_id=service_id)
    if exercice_id:
        lots = lots.filter(exercice_id=exercice_id)
    if mode in dict(ImportBatch.Mode.choices):
        lots = lots.filter(mode=mode)
    if statut in dict(ImportBatch.Statut.choices):
        lots = lots.filter(statut=statut)

    paginator = Paginator(lots, 50)
    page = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "administration/imports/liste.html",
        {
            "section_admin": "imports",
            "page": page,
            "services": Service.objects.select_related("direction").order_by("code"),
            "exercices": Exercice.objects.order_by("-annee"),
            "modes": ImportBatch.Mode.choices,
            "statuts": ImportBatch.Statut.choices,
            "service_selectionne": service_id,
            "exercice_selectionne": exercice_id,
            "mode_selectionne": mode,
            "statut_selectionne": statut,
            "querystring": _querystring_sans_page(request),
        },
    )


@admin_requis
def import_fichier(request, pk):
    lot = get_object_or_404(ImportBatch, pk=pk)
    if not lot.fichier:
        raise Http404("Aucun fichier n'est associé à cet import.")
    try:
        fichier = lot.fichier.open("rb")
    except FileNotFoundError as erreur:
        raise Http404("Le fichier de cet import est introuvable.") from erreur
    return FileResponse(
        fichier,
        as_attachment=True,
        filename=os.path.basename(lot.fichier.name),
    )
