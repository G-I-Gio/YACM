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


def fichier_sous(base, sous: str, rel: str):
    """Le fichier `base/sous/rel` quand `rel` désigne bien un fichier DANS `base/sous` (jamais un chemin absolu, jamais « .. », liens symboliques compris : le chemin réel doit
    rester sous le dossier), sinon None. Une valeur de carte quelconque (texte saisi, valeur d'un style) n'a ainsi aucun moyen de faire embarquer un fichier extérieur."""
    from pathlib import Path, PurePosixPath, PureWindowsPath
    try:
        if not rel or PureWindowsPath(rel).is_absolute() or PurePosixPath(rel).is_absolute() or PureWindowsPath(rel).drive or ".." in rel.replace("\\", "/").split("/"):
            return None
        racine = (Path(base) / sous).resolve()
        f = Path(base) / sous / rel
        reel = f.resolve()
        return f if reel.is_file() and racine in reel.parents else None
    except (OSError, ValueError):
        return None
