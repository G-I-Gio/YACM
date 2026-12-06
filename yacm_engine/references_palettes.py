"""Références d'une carte vers une entrée de la palette : une peinture `{"type": "degrade", "stops": …, "ref": "<id>"}` garde, avec ses repères
(qui servent au rendu), l'identifiant du dégradé de l'utilisateur dont elle vient. Une copie détachée n'a pas de `ref`.
Ces fonctions parcourent toute la carte (valeurs, objets libres…) : elles ne supposent pas où la peinture est rangée."""
from __future__ import annotations

import copy


def _peintures(obj, ref: str):
    """Les dictionnaires de la carte qui sont un dégradé référençant `ref` (parcours récursif)."""
    if isinstance(obj, dict):
        if obj.get("type") == "degrade" and obj.get("ref") == ref:
            yield obj
        else:
            for v in obj.values():
                yield from _peintures(v, ref)
    elif isinstance(obj, list):
        for v in obj:
            yield from _peintures(v, ref)


def compte(card: dict, ref: str) -> int:
    """Nombre d'endroits de la carte qui utilisent le dégradé `ref`."""
    return sum(1 for _ in _peintures(card, ref))


def remplacer(card: dict, ref: str, peinture: dict) -> int:
    """Remplace par `peinture` (qui garde la `ref`) chaque endroit de la carte qui référence `ref` ; renvoie le nombre de remplacements."""
    n = 0
    for p in list(_peintures(card, ref)):
        p.clear()
        p.update(copy.deepcopy(peinture))
        n += 1
    return n


def detacher(peinture: dict) -> dict:
    """Copie de la peinture sans lien avec la palette (« seulement cette carte »)."""
    out = copy.deepcopy(peinture)
    out.pop("ref", None)
    return out


def detacher_partout(card: dict, ref: str) -> int:
    """Retire le lien `ref` de chaque endroit de la carte qui le porte (les repères restent) ; renvoie leur nombre."""
    n = 0
    for p in list(_peintures(card, ref)):
        p.pop("ref", None)
        n += 1
    return n
