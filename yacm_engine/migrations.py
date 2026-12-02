"""Versions et migrations des formats de fichiers (aucune dépendance à Qt, aucune notion de jeu).

Chaque format (contenu des .yacmcard / .yacmdeck, deck.json, config.json) porte un numéro de version. Une *étape* est une fonction
`etape(objet) -> objet` qui fait passer un document de la version N à N+1 ; `monter` enchaîne les étapes nécessaires.
- version plus récente que celle que connaît le logiciel : `TropRecent` (on ne devine pas, on ne réécrit pas) ;
- version plus ancienne sans étape pour y arriver : `Abandonnee`."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable


class TropRecent(ValueError):
    def __init__(self, version: int, connue: int):
        super().__init__(f"créé par une version plus récente de YACM (format {version}, ce logiciel connaît jusqu'au {connue}) : mettez le logiciel à jour")
        self.version, self.connue = version, connue


class Abandonnee(ValueError):
    def __init__(self, version: int, minimale: int):
        super().__init__(f"format {version} abandonné (le plus ancien pris en charge est le {minimale})")
        self.version, self.minimale = version, minimale


def version_de(obj: dict, cle: str, implicite: int) -> int:
    """Version portée par le document ; absente ou invalide : `implicite` (les documents d'avant la numérotation)."""
    v = obj.get(cle, implicite) if isinstance(obj, dict) else implicite
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 1 else implicite


def monter(obj: dict, cle: str, courant: int, etapes: dict[int, Callable[[dict], dict]], implicite: int, minimale: int) -> tuple[dict, int]:
    """Amène `obj` à la version `courant`. Renvoie (document migré, version de départ). Lève TropRecent / Abandonnee."""
    depart = v = version_de(obj, cle, implicite)
    if v > courant:
        raise TropRecent(v, courant)
    if v < minimale:
        raise Abandonnee(v, minimale)
    while v < courant:
        etape = etapes.get(v)
        if etape is None:
            raise Abandonnee(depart, minimale)
        obj = etape(obj) or obj
        v += 1
        obj[cle] = v
    return obj, depart


def copie_avant_migration(chemin, version: int) -> Path | None:
    """Garde l'ancien fichier à côté (`nom.v4.bak`) avant de l'écraser par sa version migrée. Sans effet si le fichier n'existe pas."""
    chemin = Path(chemin)
    if not chemin.is_file():
        return None
    copie = chemin.with_name(f"{chemin.name}.v{version}.bak")
    if not copie.exists():                                 # la première copie est l'original : on ne l'écrase pas
        shutil.copy2(chemin, copie)
    return copie
