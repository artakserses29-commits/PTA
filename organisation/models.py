"""Directions et services de Météo Madagascar."""

from django.db import models

from core.models import TimeStampedModel


class Direction(TimeStampedModel):
    code = models.CharField(max_length=20, unique=True, verbose_name="code")
    nom = models.CharField(max_length=150, verbose_name="nom")
    actif = models.BooleanField(default=True, verbose_name="actif")

    class Meta:
        ordering = ["code"]
        verbose_name = "direction"
        verbose_name_plural = "directions"

    def __str__(self):
        return f"{self.code} — {self.nom}"


class Service(TimeStampedModel):
    direction = models.ForeignKey(
        Direction,
        on_delete=models.PROTECT,
        related_name="services",
        verbose_name="direction",
    )
    code = models.CharField(max_length=20, unique=True, verbose_name="code")
    nom = models.CharField(max_length=150, verbose_name="nom")
    actif = models.BooleanField(default=True, verbose_name="actif")

    class Meta:
        ordering = ["direction__code", "code"]
        verbose_name = "service"
        verbose_name_plural = "services"

    def __str__(self):
        return f"{self.code} — {self.nom}"
