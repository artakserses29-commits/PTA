"""Statut effectif des activités, incluant les deux niveaux de retard.

Les statuts « En retard » et « Trop tard » ne sont pas stockés en base : ils
sont déduits du trimestre prévisionnel, du trimestre de référence et des
réalisations. Les trois autres statuts (en cours, terminé, annulé) restent
stockés sur l'activité.
"""

from calendar import monthrange
from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from pta.models import Activite, Indicateur
from suivi.models import Realisation

EN_RETARD = "en_retard"
LIBELLE_EN_RETARD = "En retard"
TROP_TARD = "trop_tard"
LIBELLE_TROP_TARD = "Trop tard"
STATUTS_EFFECTIFS = list(Activite.Statut.choices) + [
    (EN_RETARD, LIBELLE_EN_RETARD),
    (TROP_TARD, LIBELLE_TROP_TARD),
]
LIBELLES_STATUTS = dict(STATUTS_EFFECTIFS)
JOURS_AVANT_TROP_TARD = 7


def trimestre_reference(exercice, aujourd_hui=None):
    """Trimestre servant de référence pour le calcul du retard.

    - exercice futur : 0, aucun retard possible ;
    - exercice courant ouvert : trimestre de la date du jour ;
    - exercice passé encore ouvert : T4 ;
    - exercice clôturé : trimestre de la clôture, ou T4 si la date manque.
    """
    aujourd_hui = aujourd_hui or timezone.localdate()

    if exercice.est_cloture:
        cloture = exercice.cloture_le
        if cloture is not None:
            if timezone.is_aware(cloture):
                cloture = timezone.localtime(cloture)
            if cloture.year == exercice.annee:
                return (cloture.month - 1) // 3 + 1
        return 4

    if exercice.annee > aujourd_hui.year:
        return 0
    if exercice.annee < aujourd_hui.year:
        return 4
    return (aujourd_hui.month - 1) // 3 + 1


def _trimestre_est_termine(exercice, aujourd_hui=None):
    """Indique si le trimestre de référence est achevé."""
    if exercice.est_cloture:
        return True
    aujourd_hui = aujourd_hui or timezone.localdate()
    return exercice.annee < aujourd_hui.year


def fin_trimestre(annee, trimestre):
    """Dernier jour calendaire d'un trimestre."""
    mois = trimestre * 3
    return date(annee, mois, monthrange(annee, mois)[1])


def _dans_la_derniere_semaine(exercice, trimestre, aujourd_hui):
    """Indique si la date est à J-7 ou moins de la fin du trimestre."""
    reste = (fin_trimestre(exercice.annee, trimestre) - aujourd_hui).days
    return 0 <= reste <= JOURS_AVANT_TROP_TARD


def statuts_effectifs(activites, exercice=None, aujourd_hui=None):
    """Retourne {activite.pk: code du statut effectif} pour les activités."""
    activites = [activite for activite in activites if activite is not None]
    if not activites:
        return {}

    exercice = exercice or activites[0].exercice
    aujourd_hui = aujourd_hui or timezone.localdate()
    q_ref = trimestre_reference(exercice, aujourd_hui)
    trimestre_termine = _trimestre_est_termine(exercice, aujourd_hui)

    if q_ref == 0:
        return {activite.pk: activite.statut for activite in activites}

    indicateurs = list(
        Indicateur.objects.filter(activite__in=activites).only(
            "pk",
            "activite_id",
            "cible_annuelle",
            "cible_t1",
            "cible_t2",
            "cible_t3",
            "cible_t4",
        )
    )
    cumuls = {
        ligne["indicateur_id"]: ligne["total"] or Decimal("0")
        for ligne in Realisation.objects.filter(
            indicateur_id__in=[indicateur.pk for indicateur in indicateurs],
            trimestre__lte=q_ref,
        )
        .values("indicateur_id")
        .annotate(total=Sum("valeur"))
    }

    par_activite = defaultdict(list)
    for indicateur in indicateurs:
        par_activite[indicateur.activite_id].append(indicateur)

    resultats = {}
    for activite in activites:
        statut = activite.statut
        if statut in (Activite.Statut.TERMINE, Activite.Statut.ANNULE):
            resultats[activite.pk] = statut
            continue

        if activite.trimestre is None:
            resultats[activite.pk] = statut
            continue

        if activite.trimestre < q_ref:
            resultats[activite.pk] = TROP_TARD
            continue

        if activite.trimestre == q_ref:
            mesurables = [
                indicateur
                for indicateur in par_activite.get(activite.pk, [])
                if (indicateur.cible_annuelle or Decimal("0")) > 0
            ]
            if mesurables:
                seuil = sum(
                    (
                        indicateur.cible_cumulee(
                            q_ref if trimestre_termine else q_ref - 1
                        )
                        for indicateur in mesurables
                    ),
                    Decimal("0.00"),
                )
                cumul = sum(
                    (
                        cumuls.get(indicateur.pk, Decimal("0"))
                        for indicateur in mesurables
                    ),
                    Decimal("0"),
                )
                if cumul < seuil:
                    if trimestre_termine or _dans_la_derniere_semaine(
                        exercice, q_ref, aujourd_hui
                    ):
                        resultats[activite.pk] = TROP_TARD
                    else:
                        resultats[activite.pk] = EN_RETARD
                    continue
            elif trimestre_termine:
                resultats[activite.pk] = TROP_TARD
                continue

        resultats[activite.pk] = statut

    return resultats
