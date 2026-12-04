"""Contrôle d'accès à l'administration métier."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def admin_requis(view):
    """Réserve une vue aux administrateurs et aux superusers."""

    @login_required
    @wraps(view)
    def vue_protegee(request, *args, **kwargs):
        if not request.user.est_admin:
            raise PermissionDenied(
                "L'administration est réservée aux administrateurs de la plateforme."
            )
        return view(request, *args, **kwargs)

    return vue_protegee
