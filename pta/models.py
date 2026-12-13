"""Référentiel du Plan de Travail Annuel.

Hiérarchie : Exercice → ObjectifGlobal → ObjectifSpécifique → Activité → Indicateur.
Le budget est porté par l'activité.
"""

from decimal import Decimal

from django.conf import settings
from django.db import models

from core.models import TimeStampedModel
from organisation.models import Service


class Exercice(TimeStampedModel):
    class Statut(models.TextChoices):
        OUVERT = "ouvert", "Ouvert"
        CLOTURE = "cloture", "Clôturé"

    annee = models.PositiveIntegerField(unique=True, verbose_name="année")
    statut = models.CharField(
        max_length=10,
        choices=Statut.choices,
        default=Statut.OUVERT,
        verbose_name="statut",
    )
    courant = models.BooleanField(
        default=False,
        verbose_name="exercice courant",
        help_text="Exercice présélectionné à l'ouverture du dashboard.",
    )
    cloture_le = models.DateTimeField(null=True, blank=True, verbose_name="clôturé le")

    class Meta:
        ordering = ["-annee"]
        verbose_name = "exercice"
        verbose_name_plural = "exercices"

    def __str__(self):
        return f"PTA {self.annee}"

    def save(self, *args, **kwargs):
        if self.courant:
            Exercice.objects.filter(courant=True).exclude(pk=self.pk).update(courant=False)
        super().save(*args, **kwargs)

    @property
    def est_cloture(self):
        return self.statut == self.Statut.CLOTURE

    @classmethod
    def par_defaut(cls):
        """Exercice affiché à l'ouverture des pages de consultation.

        L'exercice courant est prioritaire s'il porte déjà un plan. Sinon, on
        retombe sur le plus récent qui en contient un : cela évite d'ouvrir une
        année vide quand le nouvel exercice vient d'être créé.
        """
        courant = cls.objects.filter(courant=True).first()
        if courant is not None and courant.objectifs_globaux.exists():
            return courant
        return (
            cls.objects.filter(objectifs_globaux__isnull=False)
            .distinct()
            .order_by("-annee")
            .first()
            or courant
            or cls.objects.order_by("-annee").first()
        )


class ObjectifGlobal(TimeStampedModel):
    exercice = models.ForeignKey(
        Exercice,
        on_delete=models.CASCADE,
        related_name="objectifs_globaux",
        verbose_name="exercice",
    )
    service = models.ForeignKey(
        Service,
        on_delete=models.PROTECT,
        related_name="objectifs_globaux",
        verbose_name="service",
    )
    code = models.CharField(max_length=30, verbose_name="code")
    libelle = models.CharField(max_length=250, verbose_name="libellé")
    ordre = models.PositiveSmallIntegerField(default=0, verbose_name="ordre")

    class Meta:
        ordering = ["exercice", "service", "ordre", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["exercice", "service", "code"],
                name="objectif_global_code_unique_par_service",
            )
        ]
        verbose_name = "objectif global"
        verbose_name_plural = "objectifs globaux"

    def __str__(self):
        return f"{self.code} — {self.libelle}"


class ObjectifSpecifique(TimeStampedModel):
    objectif_global = models.ForeignKey(
        ObjectifGlobal,
        on_delete=models.CASCADE,
        related_name="objectifs_specifiques",
        verbose_name="objectif global",
    )
    code = models.CharField(max_length=30, verbose_name="code")
    libelle = models.CharField(max_length=250, verbose_name="libellé")
    ordre = models.PositiveSmallIntegerField(default=0, verbose_name="ordre")

    class Meta:
        ordering = ["objectif_global", "ordre", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["objectif_global", "code"],
                name="objectif_specifique_code_unique_par_global",
            )
        ]
        verbose_name = "objectif spécifique"
        verbose_name_plural = "objectifs spécifiques"

    def __str__(self):
        return f"{self.code} — {self.libelle}"


class Activite(TimeStampedModel):
    class Statut(models.TextChoices):
        EN_COURS = "en_cours", "En cours"
        TERMINE = "termine", "Terminé"
        ANNULE = "annule", "Annulé"

    class Trimestre(models.IntegerChoices):
        T1 = 1, "T1"
        T2 = 2, "T2"
        T3 = 3, "T3"
        T4 = 4, "T4"

    objectif_specifique = models.ForeignKey(
        ObjectifSpecifique,
        on_delete=models.CASCADE,
        related_name="activites",
        verbose_name="objectif spécifique",
    )
    libelle = models.CharField(max_length=250, verbose_name="libellé")
    description = models.TextField(blank=True, verbose_name="description")
    entites_impliquees = models.CharField(
        max_length=250,
        blank=True,
        verbose_name="entités impliquées",
    )
    impact_socio_economique = models.TextField(
        blank=True,
        verbose_name="impact socio-économique",
    )
    statut = models.CharField(
        max_length=20,
        choices=Statut.choices,
        default=Statut.EN_COURS,
        verbose_name="statut",
    )
    trimestre = models.PositiveSmallIntegerField(
        choices=Trimestre.choices,
        null=True,
        blank=True,
        verbose_name="trimestre prévisionnel",
        help_text="Trimestre d'achèvement prévu, indépendant du statut.",
    )
    baseline = models.PositiveIntegerField(default=0, verbose_name="baseline")
    cible_annuelle = models.PositiveIntegerField(
        default=0,
        verbose_name="cible annuelle",
    )
    ordre = models.PositiveSmallIntegerField(default=0, verbose_name="ordre")

    class Meta:
        ordering = ["objectif_specifique", "ordre", "libelle"]
        verbose_name = "activité"
        verbose_name_plural = "activités"

    def __str__(self):
        return self.libelle

    @property
    def exercice(self):
        return self.objectif_specifique.objectif_global.exercice

    @property
    def service(self):
        return self.objectif_specifique.objectif_global.service

    @property
    def est_terminee(self):
        return self.statut == self.Statut.TERMINE

    @property
    def est_annulee(self):
        return self.statut == self.Statut.ANNULE


class NotificationLue(TimeStampedModel):
    """État de lecture d'une alerte, propre à chaque utilisateur.

    La clé inclut le statut effectif : une activité lue comme « En retard »
    peut réapparaître si elle passe « Trop tard », et une activité qui vient
    d'être terminée est signalée comme une nouveauté. Une fois lue sous un
    statut donné, elle reste lue après déconnexion et reconnexion.
    """

    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications_lues",
        verbose_name="utilisateur",
    )
    activite = models.ForeignKey(
        Activite,
        on_delete=models.CASCADE,
        related_name="lectures_notification",
        verbose_name="activité",
    )
    statut = models.CharField(max_length=20, verbose_name="statut lu")

    class Meta:
        ordering = ["-cree_le"]
        verbose_name = "notification lue"
        verbose_name_plural = "notifications lues"
        constraints = [
            models.UniqueConstraint(
                fields=["utilisateur", "activite", "statut"],
                name="notification_lue_unique_par_utilisateur_activite_statut",
            )
        ]

    def __str__(self):
        return f"{self.utilisateur} — {self.activite} ({self.statut})"


class Indicateur(TimeStampedModel):
    activite = models.ForeignKey(
        Activite,
        on_delete=models.CASCADE,
        related_name="indicateurs",
        verbose_name="activité",
    )
    code = models.CharField(max_length=30, verbose_name="code")
    libelle = models.CharField(max_length=250, verbose_name="libellé")
    baseline = models.CharField(max_length=250, blank=True, verbose_name="baseline")
    unite_mesure = models.CharField(
        max_length=50,
        default="nombre",
        verbose_name="unité de mesure",
    )
    cible_annuelle = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="cible annuelle",
    )
    cible_t1 = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="cible T1",
    )
    cible_t2 = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="cible T2",
    )
    cible_t3 = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="cible T3",
    )
    cible_t4 = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="cible T4",
    )
    ordre = models.PositiveSmallIntegerField(default=0, verbose_name="ordre")

    class Meta:
        ordering = ["activite", "ordre", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["activite", "code"],
                name="indicateur_code_unique_par_activite",
            )
        ]
        verbose_name = "indicateur"
        verbose_name_plural = "indicateurs"

    def __str__(self):
        return f"{self.code} — {self.libelle}"

    def cible_pour_trimestre(self, trimestre):
        """Cible du trimestre : valeur explicite ou quart de la cible annuelle.

        Les colonnes T1 à T4 du canevas sont des incréments trimestriels.
        Si les quatre colonnes sont vides, la cible annuelle est répartie à
        25 % par trimestre. Si au moins une colonne est remplie, les colonnes
        vides valent zéro : la répartition est alors celle du canevas.
        """
        if trimestre not in (1, 2, 3, 4):
            raise ValueError("Le trimestre doit être compris entre 1 et 4.")
        valeurs = [self.cible_t1, self.cible_t2, self.cible_t3, self.cible_t4]
        if all(valeur is None for valeur in valeurs):
            if not self.cible_annuelle:
                return Decimal("0.00")
            return (self.cible_annuelle / Decimal("4")).quantize(Decimal("0.01"))
        explicite = valeurs[trimestre - 1]
        return explicite if explicite is not None else Decimal("0.00")

    def cible_cumulee(self, trimestre):
        return sum(
            (self.cible_pour_trimestre(i) for i in range(1, trimestre + 1)),
            Decimal("0.00"),
        )


class Budget(TimeStampedModel):
    activite = models.OneToOneField(
        Activite,
        on_delete=models.CASCADE,
        related_name="budget",
        verbose_name="activité",
    )
    montant_estime = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="montant estimé",
    )
    devise = models.CharField(max_length=10, default="USD", verbose_name="devise")
    financement_etat = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="financement État",
    )
    financement_ptf = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="financement PTF",
    )
    financement_autres = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name="financement Autres",
    )

    class Meta:
        verbose_name = "budget"
        verbose_name_plural = "budgets"

    def __str__(self):
        return f"Budget {self.activite.libelle}"
