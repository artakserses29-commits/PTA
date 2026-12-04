"""Comptes : un compte par service, un directeur, un administrateur."""

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrateur"
        DIRECTEUR = "directeur", "Directeur"
        CHEF_SERVICE = "chef_service", "Chef de service"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CHEF_SERVICE,
        verbose_name="rôle",
    )
    service = models.ForeignKey(
        "organisation.Service",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="utilisateurs",
        verbose_name="service",
    )
    nom_complet = models.CharField(max_length=150, blank=True, verbose_name="nom complet")

    class Meta:
        ordering = ["username"]
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"

    def __str__(self):
        return self.nom_complet or self.username

    def clean(self):
        super().clean()
        if self.role == self.Role.CHEF_SERVICE and self.service_id is None:
            raise ValidationError(
                {"service": "Un chef de service doit être rattaché à un service."}
            )
        if self.role in (self.Role.DIRECTEUR, self.Role.ADMIN) and self.service_id:
            raise ValidationError(
                {"service": "Le directeur et l'administrateur n'ont pas de service."}
            )
        if self.role == self.Role.CHEF_SERVICE and self.service_id:
            doublon = (
                type(self)
                .objects.filter(
                    role=self.Role.CHEF_SERVICE,
                    service_id=self.service_id,
                )
                .exclude(pk=self.pk)
            )
            if doublon.exists():
                raise ValidationError(
                    {
                        "service": (
                            "Un compte chef de service existe déjà pour ce service. "
                            "Chaque service dispose d'un seul compte."
                        )
                    }
                )

    @property
    def est_admin(self):
        return self.is_superuser or self.role == self.Role.ADMIN

    @property
    def est_directeur(self):
        return self.role == self.Role.DIRECTEUR

    @property
    def est_chef_service(self):
        return self.role == self.Role.CHEF_SERVICE

    @property
    def acces_global(self):
        return self.est_admin or self.est_directeur

    @property
    def peut_modifier(self):
        return self.est_admin or self.est_chef_service
