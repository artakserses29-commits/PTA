"""Journalisation des actions sensibles de la plateforme."""

from core.models import AuditLog


def journaliser(request, action, entite, entite_id="", avant=None, apres=None):
    """Enregistre une action dans le journal d'audit.

    Le mot de passe n'est jamais transmis à cette fonction : seules les
    métadonnées de l'action doivent être conservées.
    """
    AuditLog.objects.create(
        utilisateur=request.user if request.user.is_authenticated else None,
        action=action,
        entite=entite,
        entite_id=str(entite_id or ""),
        avant=avant,
        apres=apres,
    )
