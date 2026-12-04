from django.contrib import admin

from .models import Direction, Service


@admin.register(Direction)
class DirectionAdmin(admin.ModelAdmin):
    list_display = ("code", "nom", "actif")
    list_filter = ("actif",)
    search_fields = ("code", "nom")


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("code", "nom", "direction", "actif")
    list_filter = ("direction", "actif")
    search_fields = ("code", "nom")
    autocomplete_fields = ("direction",)
