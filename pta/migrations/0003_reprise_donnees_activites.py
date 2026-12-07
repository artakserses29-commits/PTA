"""Reprise des données après la refonte des activités.

- ``pas_commence`` devient ``en_cours`` ;
- la baseline et la cible annuelle de l'activité reprennent celles du premier
  indicateur ;
- le trimestre des activités terminées est déduit de leur dernière réalisation.
"""

import re
from decimal import Decimal

from django.db import migrations

STATUT_ANCIEN = "pas_commence"
STATUT_NOUVEAU = "en_cours"


def _entier(valeur):
    if valeur is None:
        return 0
    if isinstance(valeur, (int, float, Decimal)):
        return int(valeur)
    trouve = re.search(r"\d+", str(valeur))
    return int(trouve.group()) if trouve else 0


def reprendre_donnees(apps, schema_editor):
    Activite = apps.get_model("pta", "Activite")
    Realisation = apps.get_model("suivi", "Realisation")

    Activite.objects.filter(statut=STATUT_ANCIEN).update(statut=STATUT_NOUVEAU)

    for activite in Activite.objects.all().iterator():
        champs = []

        indicateur = activite.indicateurs.order_by("ordre", "code").first()
        if indicateur is not None:
            activite.baseline = _entier(indicateur.baseline)
            activite.cible_annuelle = _entier(indicateur.cible_annuelle)
            champs.extend(["baseline", "cible_annuelle"])

        if activite.statut == "termine":
            dernier = (
                Realisation.objects.filter(indicateur__activite=activite)
                .order_by("-trimestre")
                .values_list("trimestre", flat=True)
                .first()
            )
            if dernier:
                activite.trimestre = dernier
                champs.append("trimestre")

        if champs:
            activite.save(update_fields=champs)


class Migration(migrations.Migration):

    dependencies = [
        ("pta", "0002_alter_activite_options_and_more"),
        ("suivi", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(reprendre_donnees, migrations.RunPython.noop),
    ]
