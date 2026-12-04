"""Éléments de formulaire partagés par les applications."""

from django import forms


class BootstrapFormMixin:
    """Applique les classes Bootstrap aux widgets sans répéter le code."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "ordre" in self.fields:
            self.fields["ordre"].required = False
        for champ in self.fields.values():
            widget = champ.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", "form-select")
            else:
                widget.attrs.setdefault("class", "form-control")

    def clean_ordre(self):
        return self.cleaned_data.get("ordre") or 0
