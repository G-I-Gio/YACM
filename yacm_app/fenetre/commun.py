"""Petits utilitaires partagés par les morceaux de la fenêtre principale."""
from __future__ import annotations

from yacm_engine import fichiers
from yacm_engine.draw import strip_markup


def slugify(text: str, fallback="carte") -> str:
    """Nom de fichier sûr tiré d'un titre de carte (balisage retiré)."""
    return fichiers.nom_sur(strip_markup(text), fallback)
