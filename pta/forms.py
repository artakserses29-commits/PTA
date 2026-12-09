"""Formulaires de saisie du plan de travail annuel."""

from decimal import Decimal

from django import forms

from core.forms import BootstrapFormMixin

from .models import Activite, Budget, Indicateur, ObjectifGlobal, ObjectifSpecifique


def libelle_objectif_specifique(objectif):
    """Affiche aussi l'objectif global pour distinguer les rattachements."""
    return f"{objectif.objectif_global.code} · {objectif.code} — {objectif.libelle}"


class ObjectifGlobalForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = ObjectifGlobal
        fields = ["code", "libelle", "ordre"]
        widgets = {
            "libelle": forms.TextInput(attrs={"placeholder": "Ex. Fournir une station météorologique par district"}),
        }

    def __init__(self, *args, exercice=None, service=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.exercice = exercice
        self.service = service

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip()
        if not code:
            raise forms.ValidationError("Le code est obligatoire.")
        if self.exercice is not None and self.service is not None:
            doublon = ObjectifGlobal.objects.filter(
                exercice=self.exercice,
                service=self.service,
                code=code,
            )
            if self.instance.pk:
                doublon = doublon.exclude(pk=self.instance.pk)
            if doublon.exists():
                raise forms.ValidationError(
                    "Un objectif global avec ce code existe déjà pour ce service et cette année."
                )
        return code


class ObjectifSpecifiqueForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = ObjectifSpecifique
        fields = ["code", "libelle", "ordre"]
        widgets = {
            "libelle": forms.TextInput(attrs={"placeholder": "Ex. Renforcer les systèmes de surveillance"}),
        }

    def __init__(self, *args, objectif_global=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.objectif_global = objectif_global

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip()
        if not code:
            raise forms.ValidationError("Le code est obligatoire.")
        if self.objectif_global is not None:
            doublon = ObjectifSpecifique.objects.filter(
                objectif_global=self.objectif_global,
                code=code,
            )
            if self.instance.pk:
                doublon = doublon.exclude(pk=self.instance.pk)
            if doublon.exists():
                raise forms.ValidationError(
                    "Un objectif spécifique avec ce code existe déjà dans cet objectif global."
                )
        return code


class ActiviteForm(BootstrapFormMixin, forms.ModelForm):
    indicateur_libelle = forms.CharField(
        label="Indicateur",
        required=False,
        max_length=250,
        help_text=(
            "Libellé de l'indicateur suivi pour cette activité. "
            "Il alimente la colonne Indicateur du suivi trimestriel."
        ),
    )

    class Meta:
        model = Activite
        fields = [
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
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "impact_socio_economique": forms.Textarea(attrs={"rows": 2}),
        }
        help_texts = {
            "trimestre": "Prévision d'achèvement, indépendante du statut de l'activité.",
            "baseline": "Situation de départ de l'activité.",
            "cible_annuelle": "Cible prévisionnelle de l'activité pour l'année.",
        }

    def __init__(self, *args, user=None, exercice=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.exercice = exercice
        qs = ObjectifSpecifique.objects.select_related(
            "objectif_global", "objectif_global__service"
        )
        if exercice is not None:
            qs = qs.filter(objectif_global__exercice=exercice)
        if user is not None and user.est_chef_service:
            qs = qs.filter(objectif_global__service=user.service)
        self.fields["objectif_specifique"].queryset = qs.order_by(
            "objectif_global__ordre", "ordre", "code"
        )
        self.fields["objectif_specifique"].label = "Objectif spécifique"
        self.fields["objectif_specifique"].empty_label = (
            "Sélectionner un objectif spécifique…"
        )
        self.fields["objectif_specifique"].label_from_instance = (
            libelle_objectif_specifique
        )
        if not self.is_bound and self.instance and self.instance.pk:
            indicateur = self.instance.indicateurs.order_by("ordre", "pk").first()
            if indicateur is not None:
                self.initial["indicateur_libelle"] = indicateur.libelle

    def save(self, commit=True):
        activite = super().save(commit=commit)
        if not commit:
            return activite

        libelle = (self.cleaned_data.get("indicateur_libelle") or "").strip()
        if not libelle:
            return activite

        baseline = str(activite.baseline if activite.baseline is not None else "")
        cible = Decimal(activite.cible_annuelle or 0)
        indicateur = activite.indicateurs.order_by("ordre", "pk").first()
        if indicateur is None:
            Indicateur.objects.create(
                activite=activite,
                code="IND1",
                libelle=libelle,
                baseline=baseline,
                unite_mesure="nombre",
                cible_annuelle=cible,
                ordre=1,
            )
        else:
            indicateur.libelle = libelle
            indicateur.baseline = baseline
            indicateur.cible_annuelle = cible
            indicateur.save(update_fields=["libelle", "baseline", "cible_annuelle"])
        return activite

    def clean(self):
        cleaned = super().clean()
        for nom in ("baseline", "cible_annuelle"):
            valeur = cleaned.get(nom)
            if valeur is not None and valeur < 0:
                self.add_error(nom, "La valeur ne peut pas être négative.")
        return cleaned


class IndicateurForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Indicateur
        fields = [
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
        ]
        help_texts = {
            "cible_annuelle": "Cible prévisionnelle de l'année.",
            "cible_t1": "Laisser vide si la cible est répartie automatiquement.",
            "cible_t2": "Laisser vide si la cible est répartie automatiquement.",
            "cible_t3": "Laisser vide si la cible est répartie automatiquement.",
            "cible_t4": "Laisser vide si la cible est répartie automatiquement.",
        }

    def __init__(self, *args, activite=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.activite = activite

    def clean_code(self):
        code = (self.cleaned_data.get("code") or "").strip()
        if not code:
            raise forms.ValidationError("Le code est obligatoire.")
        if self.activite is not None:
            doublon = Indicateur.objects.filter(
                activite=self.activite,
                code=code,
            )
            if self.instance.pk:
                doublon = doublon.exclude(pk=self.instance.pk)
            if doublon.exists():
                raise forms.ValidationError(
                    "Un indicateur avec ce code existe déjà pour cette activité."
                )
        return code

    def clean(self):
        cleaned = super().clean()
        champs = ["cible_annuelle", "cible_t1", "cible_t2", "cible_t3", "cible_t4"]
        for nom in champs:
            valeur = cleaned.get(nom)
            if valeur is not None and valeur < 0:
                self.add_error(nom, "La cible ne peut pas être négative.")
        return cleaned


class BudgetForm(BootstrapFormMixin, forms.ModelForm):
    DEVISE_CHOICES = [
        ("USD", "USD — dollar"),
        ("EUR", "EUR — euro"),
        ("MGA", "MGA — ariary"),
    ]

    devise = forms.ChoiceField(choices=DEVISE_CHOICES, label="Devise du budget estimatif")

    class Meta:
        model = Budget
        fields = [
            "montant_estime",
            "devise",
            "financement_etat",
            "financement_ptf",
            "financement_autres",
        ]
        help_texts = {
            "financement_etat": "Montant en Ariary uniquement.",
            "financement_ptf": "Montant en Ariary uniquement.",
            "financement_autres": "Montant en Ariary uniquement.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nom in ("financement_etat", "financement_ptf", "financement_autres"):
            self.fields[nom].required = False

    def clean(self):
        cleaned = super().clean()
        for nom in ["financement_etat", "financement_ptf", "financement_autres"]:
            if cleaned.get(nom) is None:
                cleaned[nom] = Decimal("0")
        for nom in [
            "montant_estime",
            "financement_etat",
            "financement_ptf",
            "financement_autres",
        ]:
            valeur = cleaned.get(nom)
            if valeur is not None and valeur < Decimal("0"):
                self.add_error(nom, "Le montant ne peut pas être négatif.")
        montant = cleaned.get("montant_estime")
        devise = cleaned.get("devise")
        if montant is not None and not devise:
            self.add_error("devise", "Précisez la devise du budget estimatif.")
        return cleaned
