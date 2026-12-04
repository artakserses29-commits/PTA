from django.contrib import admin

from .models import Realisation


@admin.register(Realisation)
class RealisationAdmin(admin.ModelAdmin):
    list_display = ("indicateur", "trimestre", "valeur", "modifie_par", "modifie_le")
    list_filter = ("trimestre", "indicateur__activite__objectif_specifique__objectif_global__service")
    search_fields = ("indicateur__code", "indicateur__libelle")
    autocomplete_fields = ("indicateur",)
