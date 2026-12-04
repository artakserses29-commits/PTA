"""Formulaires du back-office d'administration."""

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Q

from accounts.models import User
from core.forms import BootstrapFormMixin
from organisation.models import Direction, Service
from pta.models import Exercice


class CompteForm(BootstrapFormMixin, forms.ModelForm):
    """Création et modification d'un compte, avec mot de passe à la création."""

    mot_de_passe = forms.CharField(
        label="Mot de passe",
        required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Au moins 8 caractères. Le mot de passe n'est demandé qu'à la création.",
    )
    confirmation = forms.CharField(
        label="Confirmation du mot de passe",
        required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ["nom_complet", "username", "email", "role", "service", "is_active"]
        widgets = {
            "nom_complet": forms.TextInput(attrs={"autocomplete": "off"}),
            "username": forms.TextInput(attrs={"autocomplete": "off"}),
            "email": forms.EmailInput(attrs={"autocomplete": "off"}),
        }
        labels = {
            "nom_complet": "Nom complet",
            "username": "Identifiant",
            "email": "Adresse email",
            "role": "Rôle",
            "service": "Service",
            "is_active": "Compte actif",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nom_complet"].required = True
        self.fields["email"].required = False
        self.fields["is_active"].help_text = (
            "Un compte désactivé ne peut plus se connecter, mais son historique est conservé."
        )

        services = Service.objects.select_related("direction").order_by("code")
        if self.instance.pk and self.instance.service_id:
            services = services.filter(Q(actif=True) | Q(pk=self.instance.service_id))
        else:
            services = services.filter(actif=True)
        self.fields["service"].queryset = services

        creation = not self.instance.pk
        if creation:
            self.fields["mot_de_passe"].required = True
            self.fields["confirmation"].required = True
        else:
            del self.fields["mot_de_passe"]
            del self.fields["confirmation"]

        role = (
            self.data.get("role")
            if self.is_bound
            else (self.instance.role if self.instance.pk else User.Role.CHEF_SERVICE)
        )
        self.fields["service"].required = role == User.Role.CHEF_SERVICE
        self.fields["service"].help_text = (
            "Obligatoire pour un chef de service. Le directeur et l'administrateur n'ont pas de service."
        )

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")

        if role != User.Role.CHEF_SERVICE:
            cleaned["service"] = None
        elif not cleaned.get("service"):
            self.add_error("service", "Un chef de service doit être rattaché à un service.")

        mot_de_passe = cleaned.get("mot_de_passe")
        confirmation = cleaned.get("confirmation")
        if mot_de_passe or confirmation:
            if mot_de_passe != confirmation:
                self.add_error("confirmation", "Les deux mots de passe ne correspondent pas.")
            elif mot_de_passe:
                try:
                    validate_password(mot_de_passe, self.instance)
                except ValidationError as erreur:
                    self.add_error("mot_de_passe", erreur)
        return cleaned

    def save(self, commit=True):
        utilisateur = super().save(commit=False)
        mot_de_passe = self.cleaned_data.get("mot_de_passe")
        if mot_de_passe:
            utilisateur.set_password(mot_de_passe)
        if commit:
            utilisateur.save()
        return utilisateur


class MotDePasseForm(BootstrapFormMixin, forms.Form):
    """Réinitialisation du mot de passe d'un compte."""

    mot_de_passe = forms.CharField(
        label="Nouveau mot de passe",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "id": "id_mot_de_passe"}),
        help_text="Utilisez le bouton « Générer » pour obtenir un mot de passe solide.",
    )
    confirmation = forms.CharField(
        label="Confirmation du mot de passe",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "id": "id_confirmation"}),
    )

    def __init__(self, *args, utilisateur=None, **kwargs):
        self.utilisateur = utilisateur
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        mot_de_passe = cleaned.get("mot_de_passe")
        confirmation = cleaned.get("confirmation")
        if mot_de_passe and confirmation and mot_de_passe != confirmation:
            self.add_error("confirmation", "Les deux mots de passe ne correspondent pas.")
        if mot_de_passe and mot_de_passe == confirmation:
            try:
                validate_password(mot_de_passe, self.utilisateur)
            except ValidationError as erreur:
                self.add_error("mot_de_passe", erreur)
        return cleaned


class DirectionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Direction
        fields = ["code", "nom", "actif"]
        labels = {"code": "Code", "nom": "Nom", "actif": "Direction active"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # La désactivation passe par l'action dédiée, qui vérifie les services
        # actifs rattachés. Le formulaire d'édition ne doit pas la contourner.
        if self.instance.pk:
            self.fields.pop("actif", None)

    def clean_code(self):
        return (self.cleaned_data.get("code") or "").strip().upper()

    def clean_nom(self):
        return (self.cleaned_data.get("nom") or "").strip()


class ServiceForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Service
        fields = ["direction", "code", "nom", "actif"]
        labels = {
            "direction": "Direction de rattachement",
            "code": "Code",
            "nom": "Nom",
            "actif": "Service actif",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # La désactivation passe par l'action dédiée, qui vérifie le chef de
        # service actif. Le formulaire d'édition ne doit pas la contourner.
        if self.instance.pk:
            self.fields.pop("actif", None)
        directions = Direction.objects.order_by("code")
        if self.instance.pk and self.instance.direction_id:
            directions = directions.filter(Q(actif=True) | Q(pk=self.instance.direction_id))
        else:
            directions = directions.filter(actif=True)
        self.fields["direction"].queryset = directions

    def clean_code(self):
        return (self.cleaned_data.get("code") or "").strip().upper()

    def clean_nom(self):
        return (self.cleaned_data.get("nom") or "").strip()


class ExerciceForm(BootstrapFormMixin, forms.ModelForm):
    courant = forms.BooleanField(
        label="Définir comme exercice courant",
        required=False,
        help_text="L'exercice courant est présélectionné sur le tableau de bord et le suivi.",
    )

    class Meta:
        model = Exercice
        fields = ["annee"]
        labels = {"annee": "Année"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["annee"].widget.attrs.update({"min": 2000, "max": 2100})
        if self.instance.pk:
            self.fields.pop("courant")

    def clean_annee(self):
        annee = self.cleaned_data.get("annee")
        if annee is not None and not 2000 <= annee <= 2100:
            raise ValidationError("Saisissez une année comprise entre 2000 et 2100.")
        return annee


class ClotureExerciceForm(BootstrapFormMixin, forms.Form):
    """Clôture d'un exercice, avec choix éventuel d'un nouveau courant."""

    nouveau_courant = forms.ModelChoiceField(
        label="Nouvel exercice courant",
        queryset=Exercice.objects.none(),
        required=False,
        empty_label="— Aucun exercice courant —",
        help_text="Obligatoire si l'exercice clôturé est l'exercice courant.",
    )
    confirmer_aucun = forms.BooleanField(
        label="Je confirme qu'aucun exercice ne sera courant après la clôture",
        required=False,
    )

    def __init__(self, *args, exercice=None, **kwargs):
        self.exercice = exercice
        super().__init__(*args, **kwargs)
        self.fields["nouveau_courant"].queryset = Exercice.objects.filter(
            statut=Exercice.Statut.OUVERT
        ).exclude(pk=exercice.pk).order_by("-annee")

    def clean(self):
        cleaned = super().clean()
        if self.exercice and self.exercice.courant:
            if not cleaned.get("nouveau_courant") and not cleaned.get("confirmer_aucun"):
                raise ValidationError(
                    "Choisissez un nouvel exercice courant ou confirmez qu'aucun exercice ne sera courant."
                )
        return cleaned


class SuppressionExerciceForm(BootstrapFormMixin, forms.Form):
    """Confirmation forte : l'admin doit saisir l'année à supprimer."""

    annee = forms.IntegerField(
        label="Saisissez l'année pour confirmer",
        help_text="Cette action supprime définitivement le plan, les activités, les indicateurs et les suivis.",
    )

    def __init__(self, *args, exercice=None, **kwargs):
        self.exercice = exercice
        super().__init__(*args, **kwargs)

    def clean_annee(self):
        annee = self.cleaned_data.get("annee")
        if self.exercice and annee != self.exercice.annee:
            raise ValidationError("L'année saisie ne correspond pas à l'exercice à supprimer.")
        return annee
