from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("horodatage", "utilisateur", "action", "entite", "entite_id")
    list_filter = ("action", "entite")
    search_fields = ("utilisateur__username", "entite", "entite_id")
    readonly_fields = (
        "utilisateur",
        "action",
        "entite",
        "entite_id",
        "avant",
        "apres",
        "horodatage",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
