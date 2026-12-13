"""Données partagées par tous les gabarits de l'application."""

from pta.notifications import exercice_notifications, notifications_utilisateur


def notifications(request):
    """Expose les alertes de la cloche dans toutes les pages authentifiées."""
    if not getattr(request.user, "is_authenticated", False):
        return {"notifications": None}

    # Le back-office technique Django n'affiche pas la barre de l'application.
    resolver_match = getattr(request, "resolver_match", None)
    if resolver_match is not None and resolver_match.namespace == "admin":
        return {"notifications": None}

    exercice = exercice_notifications(request)
    return {"notifications": notifications_utilisateur(request.user, exercice)}
