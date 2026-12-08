"""Noms de fichier qui s'écrivent tels quels sous Windows, macOS et Linux."""
from __future__ import annotations

import re

NOMS_RESERVES = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}     # interdits sous Windows, même avec une extension
_INTERDITS_WINDOWS = re.compile(r'[<>:"|?*\x00-\x1f]')


def nom_portable(nom: str) -> bool:
    """Un nom de fichier ou de dossier qui s'écrit tel quel partout : sans caractère interdit ni de contrôle, sans point ni espace final, sans nom réservé
    (« con », « nul »…, même avec une extension), pas démesuré. Sert à écarter, dans une archive reçue, ce qu'on ne saurait pas écrire sans surprise."""
    return bool(nom) and len(nom) <= 120 and not _INTERDITS_WINDOWS.search(nom) and nom[-1] not in ". " and nom.split(".")[0].strip().lower() not in NOMS_RESERVES


def chemin_admis(parts: list[str], dossiers) -> bool:
    """Un chemin (découpé) d'une archive reçue qu'on veut bien copier : dans un des `dossiers` autorisés, sans « .. », chaque nom portable partout."""
    return parts[0] in dossiers and ".." not in parts and all(nom_portable(x) for x in parts)
