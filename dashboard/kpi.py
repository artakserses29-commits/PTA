"""Calculs du tableau de bord PTA.

Règles :
- taux indicateur = min(100 %, cumul réalisé / cible annuelle) ;
- taux activité = moyenne des taux des indicateurs ;
- cible cumulée = somme des cibles trimestrielles (T1..Tq) ;
- retard = cible cumulée > réalisé cumulé, hors activités terminées ou annulées ;
- budget : totaux par devise, jamais additionnés entre devises.
"""

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Sum

from pta.models import Activite, ObjectifGlobal
from suivi.models import Realisation

CENT = Decimal("100")
CENTIEME = Decimal("0.01")


def arrondi(valeur):
    if valeur is None:
        return None
    return Decimal(valeur).quantize(CENTIEME, rounding=ROUND_HALF_UP)


def _cumuls(indicateurs, trimestre):
    ids = [indicateur.pk for indicateur in indicateurs]
    if not ids:
        return {}
    lignes = (
        Realisation.objects.filter(
            indicateur_id__in=ids,
            trimestre__lte=trimestre,
        )
        .values("indicateur_id")
        .annotate(total=Sum("valeur"))
    )
    return {
        ligne["indicateur_id"]: ligne["total"] or Decimal("0")
        for ligne in lignes
    }


def mesure_activite(activite, trimestre, cumuls):
    """Retourne les taux et l'écart d'une activité pour un trimestre."""
    indicateurs = [
        indicateur
        for indicateur in activite.indicateurs.all()
        if indicateur.cible_annuelle and indicateur.cible_annuelle > 0
    ]
    if not indicateurs:
        return {
            "taux_realise": None,
            "taux_cible": None,
            "ecart": None,
            "en_retard": False,
            "mesurable": False,
        }

    taux_realises = []
    taux_cibles = []
    for indicateur in indicateurs:
        cumul = cumuls.get(indicateur.pk, Decimal("0"))
        taux_realises.append(
            min(Decimal("1"), cumul / indicateur.cible_annuelle)
        )
        cible_cumulee = indicateur.cible_cumulee(trimestre)
        taux_cibles.append(
            min(Decimal("1"), cible_cumulee / indicateur.cible_annuelle)
        )

    taux_realise = sum(taux_realises, Decimal("0")) / len(taux_realises)
    taux_cible = sum(taux_cibles, Decimal("0")) / len(taux_cibles)
    ecart = (taux_cible - taux_realise) * CENT
    en_retard = (
        ecart > 0
        and activite.statut not in (Activite.Statut.TERMINE, Activite.Statut.ANNULE)
    )
    return {
        "taux_realise": arrondi(taux_realise * CENT),
        "taux_cible": arrondi(taux_cible * CENT),
        "ecart": arrondi(ecart),
        "en_retard": en_retard,
        "mesurable": True,
    }


def totaux_budget(activites):
    par_devise = defaultdict(lambda: Decimal("0"))
    etat = Decimal("0")
    ptf = Decimal("0")
    autres = Decimal("0")
    for activite in activites:
        budget = getattr(activite, "budget", None)
        if budget is None:
            continue
        if budget.montant_estime is not None:
            par_devise[budget.devise or ""] += budget.montant_estime
        etat += budget.financement_etat or Decimal("0")
        ptf += budget.financement_ptf or Decimal("0")
        autres += budget.financement_autres or Decimal("0")
    return {
        "par_devise": [
            {"devise": devise, "montant": arrondi(montant)}
            for devise, montant in sorted(par_devise.items())
        ],
        "etat": arrondi(etat),
        "ptf": arrondi(ptf),
        "autres": arrondi(autres),
    }


def services_sans_plan(exercice, services):
    ids_avec_plan = set(
        ObjectifGlobal.objects.filter(exercice=exercice)
        .values_list("service_id", flat=True)
        .distinct()
    )
    return [service for service in services if service.pk not in ids_avec_plan]


def avancement_par_service(exercice, trimestre, services):
    """Avancement synthétique de chaque service, pour la vue consolidée."""
    resultats = []
    for service in services:
        activites = list(
            Activite.objects.filter(
                objectif_specifique__objectif_global__exercice=exercice,
                objectif_specifique__objectif_global__service=service,
            ).prefetch_related("indicateurs")
        )
        indicateurs = [
            indicateur
            for activite in activites
            for indicateur in activite.indicateurs.all()
        ]
        cumuls = _cumuls(indicateurs, trimestre)
        mesures = [
            mesure_activite(activite, trimestre, cumuls)
            for activite in activites
        ]
        mesurables = [mesure for mesure in mesures if mesure["mesurable"]]
        avancement = (
            arrondi(
                sum((m["taux_realise"] for m in mesurables), Decimal("0"))
                / len(mesurables)
            )
            if mesurables
            else None
        )
        resultats.append(
            {
                "service": service,
                "code": service.code,
                "nom": service.nom,
                "avancement": avancement,
                "total": len(activites),
                "en_retard": sum(1 for m in mesures if m["en_retard"]),
            }
        )
    return resultats


def donnees_dashboard(user, exercice, trimestre, filtres=None):
    filtres = filtres or {}
    activites_qs = (
        Activite.objects.filter(
            objectif_specifique__objectif_global__exercice=exercice
        )
        .select_related(
            "objectif_specifique",
            "objectif_specifique__objectif_global",
            "objectif_specifique__objectif_global__service",
            "objectif_specifique__objectif_global__service__direction",
            "budget",
        )
        .prefetch_related("indicateurs")
        .order_by(
            "objectif_specifique__objectif_global__service__code",
            "objectif_specifique__objectif_global__ordre",
            "objectif_specifique__ordre",
            "ordre",
            "code",
        )
    )

    if not user.acces_global:
        activites_qs = activites_qs.filter(
            objectif_specifique__objectif_global__service=user.service
        )

    direction_id = filtres.get("direction")
    if direction_id:
        activites_qs = activites_qs.filter(
            objectif_specifique__objectif_global__service__direction_id=direction_id
        )

    service_id = filtres.get("service")
    if service_id and user.acces_global:
        activites_qs = activites_qs.filter(
            objectif_specifique__objectif_global__service_id=service_id
        )

    statut = filtres.get("statut")
    if statut:
        activites_qs = activites_qs.filter(statut=statut)

    recherche = (filtres.get("q") or "").strip()
    if recherche:
        activites_qs = activites_qs.filter(libelle__icontains=recherche)

    activites = list(activites_qs)
    total = len(activites)
    indicateurs = [
        indicateur for activite in activites for indicateur in activite.indicateurs.all()
    ]
    cumuls = _cumuls(indicateurs, trimestre)

    lignes = []
    mesures = []
    compteurs = {code: 0 for code, _ in Activite.Statut.choices}
    en_retard = 0
    activites_suivies = 0
    for activite in activites:
        mesure = mesure_activite(activite, trimestre, cumuls)
        mesures.append(mesure)
        compteurs[activite.statut] += 1
        if mesure["mesurable"] and activite.statut not in (
            Activite.Statut.TERMINE,
            Activite.Statut.ANNULE,
        ):
            activites_suivies += 1
        if mesure["en_retard"]:
            en_retard += 1
        budget = getattr(activite, "budget", None)
        lignes.append(
            {
                "activite": activite,
                "service": activite.service,
                "direction": activite.service.direction,
                "mesure": mesure,
                "budget": budget,
            }
        )

    # Les priorités sont calculées avant le filtre « retard seulement ».
    priorites = sorted(
        (ligne for ligne in lignes if ligne["mesure"]["en_retard"]),
        key=lambda ligne: ligne["mesure"]["ecart"] or Decimal("0"),
        reverse=True,
    )[:5]

    # Les activités en retard peuvent être filtrées après calcul.
    # Les KPI restent calculés sur l'ensemble filtré, pas sur le sous-ensemble affiché.
    if filtres.get("retard") == "1":
        lignes = [ligne for ligne in lignes if ligne["mesure"]["en_retard"]]

    mesurables = [mesure for mesure in mesures if mesure["mesurable"]]
    avancement = (
        arrondi(sum((m["taux_realise"] for m in mesurables), Decimal("0")) / len(mesurables))
        if mesurables
        else None
    )
    cible_moyenne = (
        arrondi(sum((m["taux_cible"] for m in mesurables), Decimal("0")) / len(mesurables))
        if mesurables
        else None
    )
    couleurs = {
        Activite.Statut.PAS_COMMENCE: "secondary",
        Activite.Statut.EN_COURS: "primary",
        Activite.Statut.TERMINE: "success",
        Activite.Statut.ANNULE: "dark",
    }
    repartition = [
        {
            "code": code,
            "libelle": libelle,
            "nombre": compteurs[code],
            "pourcentage": round(compteurs[code] * 100 / total, 1) if total else 0,
            "couleur": couleurs.get(code, "secondary"),
        }
        for code, libelle in Activite.Statut.choices
    ]
    retard_pourcentage = (
        round(en_retard * 100 / activites_suivies, 1) if activites_suivies else 0
    )

    segments = []
    curseur = Decimal("0")
    non_nuls = [item for item in repartition if item["nombre"]]
    for position, item in enumerate(non_nuls):
        fin = (
            Decimal("100")
            if position == len(non_nuls) - 1
            else curseur + Decimal(item["nombre"]) * 100 / Decimal(total)
        )
        segments.append(
            f"var(--statut-{item['code']}) {curseur:.4f}% {fin:.4f}%"
        )
        curseur = fin
    donut = ", ".join(segments) or "#eef2f6 0% 100%"

    services = user.service and [user.service] or []
    if user.acces_global:
        from organisation.models import Service

        services_qs = Service.objects.filter(actif=True).select_related("direction")
        if direction_id:
            services_qs = services_qs.filter(direction_id=direction_id)
        if service_id:
            services_qs = services_qs.filter(pk=service_id)
        services = list(services_qs)
    sans_plan = services_sans_plan(exercice, services)
    avancement_services = (
        avancement_par_service(exercice, trimestre, services)
        if user.acces_global
        else []
    )

    return {
        "exercice": exercice,
        "trimestre": trimestre,
        "lignes": lignes,
        "total": total,
        "affichees": len(lignes),
        "compteurs": compteurs,
        "en_retard": en_retard,
        "retard_pourcentage": retard_pourcentage,
        "repartition": repartition,
        "donut": donut,
        "priorites": priorites,
        "avancement": avancement,
        "cible_moyenne": cible_moyenne,
        "budget": totaux_budget(activites),
        "services_sans_plan": sans_plan,
        "avancement_services": avancement_services,
        "filtres": filtres,
    }


def detail_activite(activite, trimestre):
    indicateurs = list(activite.indicateurs.all())
    cumuls = _cumuls(indicateurs, trimestre)
    lignes_indicateurs = []
    for indicateur in indicateurs:
        cumul = cumuls.get(indicateur.pk, Decimal("0"))
        taux = None
        if indicateur.cible_annuelle and indicateur.cible_annuelle > 0:
            taux = arrondi(
                min(Decimal("1"), cumul / indicateur.cible_annuelle) * CENT
            )
        realisations = {
            realisation.trimestre: realisation
            for realisation in indicateur.realisations.all()
        }
        trimestres = []
        for numero in range(1, 5):
            realisation = realisations.get(numero)
            trimestres.append(
                {
                    "trimestre": numero,
                    "valeur": realisation.valeur if realisation else None,
                    "cible": indicateur.cible_pour_trimestre(numero),
                    "commentaire": realisation.commentaire if realisation else "",
                }
            )
        lignes_indicateurs.append(
            {
                "indicateur": indicateur,
                "cible_cumulee": indicateur.cible_cumulee(trimestre),
                "cumul": cumul,
                "taux": taux,
                "trimestres": trimestres,
                "courant": trimestres[trimestre - 1],
            }
        )
    mesure = mesure_activite(activite, trimestre, cumuls)
    return {
        "activite": activite,
        "trimestre": trimestre,
        "mesure": mesure,
        "indicateurs": lignes_indicateurs,
        "budget": getattr(activite, "budget", None),
    }
