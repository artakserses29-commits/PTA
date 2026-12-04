"""Tags de gabarit pour les fichiers statiques versionnés."""

from pathlib import Path

from django import template
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import staticfiles_storage

register = template.Library()


@register.simple_tag
def asset(path: str) -> str:
    """Renvoie l'URL du fichier statique avec une version basée sur sa date.

    Le paramètre ``v`` change dès que le fichier est modifié : le navigateur
    recharge alors la nouvelle version au lieu de réutiliser son cache.
    """
    url = staticfiles_storage.url(path)
    absolute = finders.find(path)
    if not absolute:
        return url

    try:
        version = int(Path(absolute).stat().st_mtime)
    except OSError:
        return url

    separator = "&" if "?" in url else "?"
    return f"{url}{separator}v={version}"
