"""Notifications de la barre du haut.

Les alertes sont calculées à la volée à partir des statuts effectifs :
« Trop tard », « En retard » et « Terminé ». L'état lu/non lu est stocké en
base par utilisateur, activité et statut : une alerte lue disparaît
durablement, même après déconnexion, tandis qu'une nouvelle alerte reste
visible jusqu'à sa lecture.
"""

from core.filtres import valeur_session_filtre
from pta.models import Activite, Exercice, NotificationLue
from pta.statuts import EN_RETARD, TROP_TARD, statuts_effectifs

LIMITE_PAR_GROUPE = 5

CODES_ALERTE = (TROP_TARD, EN_RETARD, Activite.Statut.TERMINE)

GROUPES = (
    (TROP_TARD, "Trop tard"),
    (EN_RETARD, "En retard"),
    (Activite.Statut.TERMINE, "Terminé"),
)


def exercice_notifications(request):
    """Exercice affiché dans la cloche.

    On suit l'exercice mémorisé dans les filtres de consultation lorsqu'il
    existe encore ; sinon on retombe sur l'exercice par défaut, comme le
    tableau de bord.
    """
    exercice_id = valeur_session_filtre(request, "exercice")
    if exercice_id:
        try:
            exercice_id = int(exercice_id)
        except (TypeError, ValueError):
            exercice_id = None
        if exercice_id is not None:
            exercice = Exercice.objects.filter(pk=exercice_id).first()
            if exercice is not None:
                return exercice
    return Exercice.par_defaut()


def _activites_du_perimetre(user, exercice):
    """Activités visibles par l'utilisateur pour l'exercice donné."""
    activites = Activite.objects.filter(
        objectif_specifique__objectif_global__exercice=exercice,
    ).select_related("objectif_specifique__objectif_global__service")

    if not user.acces_global:
        if user.service_id is None:
            return activites.none()
        activites = activites.filter(
            objectif_specifique__objectif_global__service_id=user.service_id
        )

    # Les activités annulées ne font pas partie des alertes.
    return activites.exclude(statut=Activite.Statut.ANNULE)


def _etat_notifications(user, exercice):
    """Retourne les activités du périmètre, leurs statuts et les alertes lues."""
    activites = list(_activites_du_perimetre(user, exercice))
    statuts = statuts_effectifs(activites, exercice)
    lues = set(
        NotificationLue.objects.filter(
            utilisateur=user,
            activite__objectif_specifique__objectif_global__exercice=exercice,
        ).values_list("activite_id", "statut")
    )
    return activites, statuts, lues


def entrees_non_lues(user, exercice=None):
    """Liste des couples (activité, statut effectif) encore non lus."""
    if user is None or not getattr(user, "is_authenticated", False):
        return []

    exercice = exercice or Exercice.par_defaut()
    if exercice is None:
        return []

    activites, statuts, lues = _etat_notifications(user, exercice)
    entrees = []
    for activite in activites:
        statut = statuts.get(activite.pk, activite.statut)
        if statut in CODES_ALERTE and (activite.pk, statut) not in lues:
            entrees.append((activite, statut))
    return entrees


def _cle_tri_alerte(activite):
    return (
        activite.trimestre or 99,
        activite.service.code,
        activite.ordre,
        activite.libelle,
    )


def _cle_tri_terminee(activite):
    return (
        -(activite.trimestre or 0),
        activite.service.code,
        activite.ordre,
        activite.libelle,
    )


def notifications_utilisateur(user, exercice=None, limite=LIMITE_PAR_GROUPE):
    """Prépare les alertes non lues de la cloche pour un utilisateur.

    Retourne ``None`` si aucun exercice n'est disponible. Sinon, un dictionnaire
    avec l'exercice, les groupes d'activités non lues et le nombre d'alertes à
    afficher dans le badge. Les trois groupes comptent : une activité terminée
    reste signalée tant qu'elle n'a pas été lue.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return None

    exercice = exercice or Exercice.par_defaut()
    if exercice is None:
        return None

    activites, statuts, lues = _etat_notifications(user, exercice)

    groupes = []
    for code, libelle in GROUPES:
        elements = [
            activite
            for activite in activites
            if statuts.get(activite.pk, activite.statut) == code
            and (activite.pk, code) not in lues
        ]
        if code == Activite.Statut.TERMINE:
            elements.sort(key=_cle_tri_terminee)
        else:
            elements.sort(key=_cle_tri_alerte)

        groupes.append(
            {
                "code": code,
                "libelle": libelle,
                "nombre": len(elements),
                "activites": [
                    {
                        "pk": activite.pk,
                        "libelle": activite.libelle,
                        "service_code": activite.service.code,
                        "trimestre": activite.trimestre,
                    }
                    for activite in elements[:limite]
                ],
            }
        )

    badge = sum(groupe["nombre"] for groupe in groupes)

    return {
        "exercice": exercice,
        "groupes": groupes,
        "badge": badge,
        "badge_affiche": "99+" if badge > 99 else str(badge),
        "total": badge,
        "acces_global": user.acces_global,
    }
