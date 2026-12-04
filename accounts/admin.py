from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        (
            "PTA",
            {
                "fields": ("role", "service", "nom_complet"),
                "description": "Un compte par service. Le directeur et l'administrateur n'ont pas de service.",
            },
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "PTA",
            {
                "fields": ("role", "service", "nom_complet"),
            },
        ),
    )
    list_display = ("username", "nom_complet", "role", "service", "is_active")
    list_filter = ("role", "service", "is_active")
    search_fields = ("username", "nom_complet", "email")
