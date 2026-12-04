from django.contrib import admin

from .models import ImportBatch


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ("service", "exercice", "mode", "statut", "cree_le")
    list_filter = ("statut", "mode", "service", "exercice")
    search_fields = ("service__code", "service__nom")
    readonly_fields = ("cree_le", "modifie_le")
