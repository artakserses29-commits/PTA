"""Modèles communs et journal d'audit."""

from django.conf import settings
from django.db import models


class TimeStampedModel(models.Model):
    cree_le = models.DateTimeField(auto_now_add=True, verbose_name="créé le")
    modifie_le = models.DateTimeField(auto_now=True, verbose_name="modifié le")

    class Meta:
        abstract = True


class AuditLog(models.Model):
    """Trace les écritures importantes : qui, quoi, avant, après."""

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="actions_audit",
    )
    action = models.CharField(max_length=50)
    entite = models.CharField(max_length=50)
    entite_id = models.CharField(max_length=50, blank=True)
    avant = models.JSONField(null=True, blank=True)
    apres = models.JSONField(null=True, blank=True)
    horodatage = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-horodatage"]
        verbose_name = "journal d'audit"
        verbose_name_plural = "journal d'audit"

    def __str__(self):
        return f"{self.horodatage:%d/%m/%Y %H:%M} — {self.action} {self.entite}"
