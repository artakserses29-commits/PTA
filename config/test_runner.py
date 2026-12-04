"""Exécuteur de tests compatible avec Python 3.12.0a4.

Cette version alpha de Python ne fournit pas l'argument ``durations``
attendu par Django 5 ; on le retire lorsqu'il n'est pas supporté.
"""

import inspect
import unittest

from django.test.runner import DiscoverRunner


class CompatDiscoverRunner(DiscoverRunner):
    def get_test_runner_kwargs(self):
        kwargs = super().get_test_runner_kwargs()
        supporte = "durations" in inspect.signature(
            unittest.TextTestRunner.__init__
        ).parameters
        if not supporte:
            kwargs.pop("durations", None)
        return kwargs
