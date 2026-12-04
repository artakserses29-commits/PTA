"""Lots d'import Excel."""

from django.conf import settings
from django.db import models

from core.models import TimeStampedModel
from organisation.models import Service
from pta.models import Exercice


class ImportBatch(TimeStampedModel):
    class Mode(models.TextChoices):
        CREATION = "creation", "Création"
        MISE_A_JOUR = "mise_a_jour", "Mise à jour"
        REMPLACEMENT = "remplacement", "Remplacement"

    class Statut(models.TextChoices):
        ANALYSE = "analyse", "Analysé"
        APPLIQUE = "applique", "Appliqué"
        ERREUR = "erreur", "Erreur"
        ANNULE = "annule", "Annulé"

    service = models.ForeignKey(
        Service,
        on_delete=models.PROTECT,
        related_name="imports",
        verbose_name="service",
    )
    exercice = models.ForeignKey(
        Exercice,
        on_delete=models.PROTECT,
        related_name="imports",
        verbose_name="exercice",
    )
    fichier = models.FileField(upload_to="imports/%Y/%m/", verbose_name="fichier")
    mode = models.CharField(max_length=20, choices=Mode.choices, default=Mode.CREATION)
    statut = models.CharField(
        max_length=20,
        choices=Statut.choices,
        default=Statut.ANALYSE,
    )
    rapport = models.JSONField(default=dict, blank=True, verbose_name="rapport")
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="imports_lances",
        verbose_name="créé par",
    )

    class Meta:
        ordering = ["-cree_le"]
        verbose_name = "lot d'import"
        verbose_name_plural = "lots d'import"

    def __str__(self):
        return f"Import {self.service.code} — {self.cree_le:%d/%m/%Y %H:%M}"
