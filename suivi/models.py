"""Suivi trimestriel des indicateurs."""

from django.conf import settings
from django.db import models

from core.models import TimeStampedModel
from pta.models import Indicateur


class Realisation(TimeStampedModel):
    class Trimestre(models.IntegerChoices):
        T1 = 1, "T1"
        T2 = 2, "T2"
        T3 = 3, "T3"
        T4 = 4, "T4"

    indicateur = models.ForeignKey(
        Indicateur,
        on_delete=models.CASCADE,
        related_name="realisations",
        verbose_name="indicateur",
    )
    trimestre = models.PositiveSmallIntegerField(
        choices=Trimestre.choices,
        verbose_name="trimestre",
    )
    valeur = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        verbose_name="valeur réalisée",
    )
    commentaire = models.CharField(max_length=250, blank=True, verbose_name="commentaire")
    modifie_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="realisations_saisies",
        verbose_name="modifié par",
    )

    class Meta:
        ordering = ["indicateur", "trimestre"]
        constraints = [
            models.UniqueConstraint(
                fields=["indicateur", "trimestre"],
                name="realisation_unique_par_indicateur_et_trimestre",
            )
        ]
        verbose_name = "réalisation"
        verbose_name_plural = "réalisations"

    def __str__(self):
        return f"{self.indicateur.code} — T{self.trimestre} : {self.valeur}"
