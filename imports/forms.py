"""Formulaires d'import et d'export Excel."""

from django import forms


class ImportCanevasForm(forms.Form):
    MODES = [
        ("auto", "Automatique"),
        ("creation", "Création"),
        ("mise_a_jour", "Mise à jour"),
        ("remplacement", "Remplacement"),
    ]

    fichier = forms.FileField(
        label="Fichier Excel (.xlsx)",
        widget=forms.FileInput(attrs={"accept": ".xlsx", "class": "form-control"}),
        help_text="Le canevas officiel d'un service et d'une année.",
    )
    mode = forms.ChoiceField(
        label="Mode d'import",
        choices=MODES,
        initial="auto",
        widget=forms.Select(attrs={"class": "form-select"}),
        help_text="Automatique : création si le plan n'existe pas, mise à jour s'il existe et que le fichier contient les codes.",
    )

    def clean_fichier(self):
        fichier = self.cleaned_data["fichier"]
        if not fichier.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Seuls les fichiers .xlsx sont acceptés.")
        if fichier.size > 10 * 1024 * 1024:
            raise forms.ValidationError("Le fichier ne doit pas dépasser 10 Mo.")
        return fichier
