"""Noms des objets libres : numérotation automatique (« Encart de texte 2 ») et renommage."""
from __future__ import annotations

import re


def nom_unique(nom: str, existants) -> str:
    """`nom` s'il est libre, sinon `nom 2`, `nom 3`… (un numéro déjà en fin de nom est remplacé, pas empilé)."""
    pris = {str(n) for n in existants}
    if nom not in pris:
        return nom
    base = re.sub(r"\s+\d+$", "", nom) or nom
    n = 2
    while f"{base} {n}" in pris:
        n += 1
    return f"{base} {n}"
