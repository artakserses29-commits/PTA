from django.contrib import admin
from django.utils import timezone

from .models import Activite, Budget, Exercice, Indicateur, ObjectifGlobal, ObjectifSpecifique


class ObjectifSpecifiqueInline(admin.TabularInline):
    model = ObjectifSpecifique
    extra = 0
    fields = ("code", "libelle", "ordre")


@admin.register(Exercice)
class ExerciceAdmin(admin.ModelAdmin):
    list_display = ("annee", "statut", "courant", "cloture_le")
    list_filter = ("statut", "courant")
    search_fields = ("annee",)
    actions = ("cloturer", "reouvrir")

    @admin.action(description="Clôturer les exercices sélectionnés")
    def cloturer(self, request, queryset):
        nombre = 0
        for exercice in queryset:
            if exercice.est_cloture:
                continue
            exercice.statut = Exercice.Statut.CLOTURE
            exercice.cloture_le = timezone.now()
            exercice.save(update_fields=["statut", "cloture_le", "modifie_le"])
            nombre += 1
        self.message_user(
            request,
            f"{nombre} exercice(s) clôturé(s). Les plans et suivis sont désormais en lecture seule.",
        )

    @admin.action(description="Réouvrir les exercices sélectionnés")
    def reouvrir(self, request, queryset):
        nombre = 0
        for exercice in queryset:
            if not exercice.est_cloture:
                continue
            exercice.statut = Exercice.Statut.OUVERT
            exercice.cloture_le = None
            exercice.save(update_fields=["statut", "cloture_le", "modifie_le"])
            nombre += 1
        self.message_user(
            request,
            f"{nombre} exercice(s) réouvert(s). Les chefs de service peuvent à nouveau saisir.",
        )


@admin.register(ObjectifGlobal)
class ObjectifGlobalAdmin(admin.ModelAdmin):
    list_display = ("code", "libelle", "service", "exercice", "ordre")
    list_filter = ("exercice", "service__direction", "service")
    search_fields = ("code", "libelle")
    autocomplete_fields = ("service",)
    inlines = [ObjectifSpecifiqueInline]


class IndicateurInline(admin.TabularInline):
    model = Indicateur
    extra = 0
    fields = (
        "code",
        "libelle",
        "baseline",
        "unite_mesure",
        "cible_annuelle",
        "cible_t1",
        "cible_t2",
        "cible_t3",
        "cible_t4",
        "ordre",
    )


class BudgetInline(admin.StackedInline):
    model = Budget
    extra = 0
    fields = (
        "montant_estime",
        "devise",
        "financement_etat",
        "financement_ptf",
        "financement_autres",
    )


@admin.register(ObjectifSpecifique)
class ObjectifSpecifiqueAdmin(admin.ModelAdmin):
    list_display = ("code", "libelle", "objectif_global", "ordre")
    list_filter = ("objectif_global__exercice", "objectif_global__service")
    search_fields = ("code", "libelle")
    autocomplete_fields = ("objectif_global",)


@admin.register(Activite)
class ActiviteAdmin(admin.ModelAdmin):
    list_display = ("libelle", "service", "statut", "trimestre", "baseline", "cible_annuelle", "ordre")
    list_filter = ("statut", "trimestre", "objectif_specifique__objectif_global__service")
    search_fields = ("libelle",)
    autocomplete_fields = ("objectif_specifique",)
    inlines = [IndicateurInline, BudgetInline]
    fields = (
        "objectif_specifique",
        "libelle",
        "description",
        "entites_impliquees",
        "impact_socio_economique",
        "statut",
        "trimestre",
        "baseline",
        "cible_annuelle",
        "ordre",
    )

    @admin.display(description="service")
    def service(self, obj):
        return obj.service


@admin.register(Indicateur)
class IndicateurAdmin(admin.ModelAdmin):
    list_display = ("code", "libelle", "activite", "cible_annuelle")
    list_filter = ("activite__objectif_specifique__objectif_global__service",)
    search_fields = ("code", "libelle")
    autocomplete_fields = ("activite",)


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("activite", "montant_estime", "devise", "financement_etat", "financement_ptf")
    list_filter = ("devise",)
    search_fields = ("activite__libelle",)
    autocomplete_fields = ("activite",)
