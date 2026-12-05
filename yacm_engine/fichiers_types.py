"""Types que contient un fichier .yacmcard / .yacmdeck (pack embarqué) et qui manquent au pack installé."""
from __future__ import annotations

import zipfile
from pathlib import Path

from .fichiers import est_conteneur


def types_embarques(path) -> set[str]:
    """Identifiants des types que le fichier embarque (`pack/types/<id>.json`)."""
    if not est_conteneur(path):
        return set()
    with zipfile.ZipFile(path) as zf:
        return {Path(n).stem for n in zf.namelist() if n.startswith("pack/types/") and n.endswith(".json")}


def types_absents(path, contenu: dict, dossier_pack: Path | None, dossier_perso: Path) -> list[str]:
    """Types utilisés par les cartes du fichier, inclus dans le fichier, mais absents du pack installé et des types personnels de l'utilisateur
    (un type personnel venu d'un autre ordinateur, par exemple)."""
    if dossier_pack is None:                                                          # pack non installé : le fichier l'embarque en entier
        return []
    cartes = [contenu["carte"]] if isinstance(contenu.get("carte"), dict) else list((contenu.get("cartes") or {}).values())
    utilises = {str(c["type"]) for c in cartes if isinstance(c, dict) and c.get("type")}
    return sorted(t for t in utilises & types_embarques(path) if not (dossier_pack / "types" / f"{t}.json").is_file() and not (dossier_perso / t / "type.json").is_file())
