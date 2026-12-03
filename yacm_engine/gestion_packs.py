"""Packs installés : exporter un pack en archive (relue par l'import d'un pack) et supprimer un pack installé par l'utilisateur, avec ou sans ses données.

Un pack livré avec YACM ne se supprime pas ; on peut en revanche l'exporter. Les données de l'utilisateur (`DONNEES/<pack>/` : types, styles, collections, images)
sont gardées par défaut à la suppression : on les retrouve en réinstallant le pack."""
from __future__ import annotations

import json
import re
import shutil
import zipfile
from pathlib import Path

from .i18n import tr

_ID = re.compile(r"[A-Za-z0-9_\-]+")


def _ignore(chemin: Path) -> bool:
    return "__pycache__" in chemin.parts or chemin.suffix == ".pyc"


def exporter(dossier, chemin) -> Path:
    """Écrit le pack `dossier` dans l'archive `chemin` (un dossier racine portant l'identifiant du pack). Renvoie le chemin de l'archive."""
    dossier, chemin = Path(dossier), Path(chemin)
    try:
        pid = json.loads((dossier / "pack.json").read_text(encoding="utf-8")).get("id") or dossier.name
    except (OSError, ValueError) as exc:
        raise ValueError(tr("ce dossier n'est pas un pack lisible")) from exc
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_name(chemin.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(dossier.rglob("*")):
            if f.is_file() and not _ignore(f.relative_to(dossier)):
                zf.write(f, f"{pid}/{f.relative_to(dossier).as_posix()}")
    tmp.replace(chemin)
    return chemin


def dossier_installe(user, pid: str) -> Path | None:
    """Le dossier du pack `pid` installé par l'utilisateur (`USERDATA/PACKS`), None s'il n'y en a pas."""
    base = Path(user) / "PACKS"
    if not _ID.fullmatch(pid or "") or not base.is_dir():
        return None
    for p in sorted(base.iterdir()):
        try:
            if p.is_dir() and json.loads((p / "pack.json").read_text(encoding="utf-8")).get("id", p.name) == pid:
                return p
        except (OSError, ValueError):
            continue
    return None


def donnees(user, pid: str) -> int:
    """Taille (en octets) des données de l'utilisateur pour ce pack ; 0 s'il n'en a pas."""
    d = Path(user) / "DONNEES" / pid
    return sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) if _ID.fullmatch(pid or "") and d.is_dir() else 0


def supprimer(racine, user, pid: str, ouvert: str | None = None, avec_donnees: bool = False) -> dict:
    """Supprime le pack installé `pid`. `ouvert` : l'identifiant du pack actif (refusé). Renvoie {"livre": un pack livré de même identifiant prend la place, "donnees": données supprimées}.
    ValueError (rien n'est supprimé) si le pack est ouvert, livré avec YACM ou inconnu."""
    if pid == ouvert:
        raise ValueError(tr("Ce pack est ouvert : ouvrez-en un autre avant de le supprimer."))
    dossier = dossier_installe(user, pid)
    if dossier is None:
        raise ValueError(tr("Seul un pack installé par vous peut être supprimé."))
    shutil.rmtree(dossier)
    supprimees = False
    if avec_donnees and (Path(user) / "DONNEES" / pid).is_dir():
        shutil.rmtree(Path(user) / "DONNEES" / pid)
        supprimees = True
    livre = any((p / "pack.json").is_file() and _id_de(p) == pid for p in sorted((Path(racine) / "PACKS").glob("*")))
    return {"livre": livre, "donnees": supprimees}


def _id_de(p: Path) -> str:
    try:
        return json.loads((p / "pack.json").read_text(encoding="utf-8")).get("id", p.name)
    except (OSError, ValueError):
        return p.name
