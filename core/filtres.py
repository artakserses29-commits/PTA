"""Mémorisation des filtres de consultation entre les pages.

Le tableau de bord, le suivi et le plan partagent le même état de filtres
(exercice, trimestre, service…). Une valeur choisie sur une page est reprise
sur les autres tant que l'utilisateur ne la modifie pas.
"""

CLE_SESSION = "filtres_consultation"
CLE_PONCTUEL = "filtre_ponctuel"

CHAMPS = (
    "exercice",
    "trimestre",
    "service",
    "direction",
    "statut",
    "q",
)


def etat(request):
    """Retourne les filtres mémorisés, en ignorant les clés inconnues."""
    valeurs = request.session.get(CLE_SESSION, {})
    if not isinstance(valeurs, dict):
        return {}
    return {champ: valeurs[champ] for champ in CHAMPS if champ in valeurs}


def memoriser_filtres(request, champs=CHAMPS):
    """Enregistre les filtres explicitement présents dans la requête.

    Un lien de navigation sans paramètre ne modifie pas l'état : seules les
    valeurs transmises par un formulaire ou un lien filtré sont mémorisées.
    """
    valeurs = etat(request)
    modifie = False
    for champ in champs:
        if champ in request.GET:
            valeur = request.GET.get(champ, "")
            if valeurs.get(champ) != valeur:
                valeurs[champ] = valeur
                modifie = True
    if modifie:
        request.session[CLE_SESSION] = valeurs


def valeur_filtre(request, champ, defaut=None):
    """Valeur d'un filtre : paramètre d'URL prioritaire, puis session."""
    if champ in request.GET:
        return request.GET.get(champ)
    return etat(request).get(champ, defaut)


def valeur_session_filtre(request, champ, defaut=None):
    """Valeur mémorisée uniquement, sans tenir compte de l'URL."""
    return etat(request).get(champ, defaut)


def memoriser_filtre_ponctuel(request, valeurs):
    """Enregistre un filtre appliqué à la prochaine page, puis oublié.

    Utilisé par les liens de notification : le tableau de bord s'ouvre filtré
    sur l'activité, mais un rechargement retrouve les filtres habituels.
    """
    request.session[CLE_PONCTUEL] = {
        champ: str(valeurs[champ])
        for champ in CHAMPS
        if champ in valeurs
    }


def consommer_filtre_ponctuel(request):
    """Lit puis efface le filtre ponctuel."""
    valeurs = request.session.pop(CLE_PONCTUEL, None)
    if not isinstance(valeurs, dict):
        return {}
    return {champ: valeurs[champ] for champ in CHAMPS if champ in valeurs}


def oublier_filtres(request):
    """Efface la mémoire des filtres pour revenir aux valeurs par défaut."""
    request.session.pop(CLE_SESSION, None)
    request.session.pop(CLE_PONCTUEL, None)
