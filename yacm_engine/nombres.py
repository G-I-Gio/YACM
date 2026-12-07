"""Contrôle des nombres lus dans un fichier (JSON accepte `Infinity` et `NaN`, que Python lit comme des flottants) : un seul endroit pour la règle.
Un booléen n'est jamais un nombre ici (`True` est un `int` en Python)."""
from __future__ import annotations

import math


def fini(v) -> bool:
    """Nombre réel fini (ni booléen, ni `Infinity`, ni `NaN`)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def positif(v) -> bool:
    """Nombre fini strictement positif."""
    return fini(v) and v > 0


def positif_ou_nul(v) -> bool:
    """Nombre fini supérieur ou égal à zéro."""
    return fini(v) and v >= 0
