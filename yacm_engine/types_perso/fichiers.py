"""Fichiers d'un type personnel : dossier, écriture JSON, identifiants, copie des images et des polices."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import time
from pathlib import Path

from .. import json_sur


IMG_EXTS = (".png", ".webp", ".jpg", ".jpeg", ".bmp")


DOSSIER = "types_perso"


# --------------------------------------------------------------------------- outils
def nettoyer(obj):
    """Copie profonde sans les clés internes (`_origine`, `_chemin`, `_parent`…)."""
    if isinstance(obj, dict):
        return {k: nettoyer(v) for k, v in obj.items() if not str(k).startswith("_")}
    if isinstance(obj, list):
        return [nettoyer(v) for v in obj]
    return copy.deepcopy(obj)


def empreinte(obj) -> str:
    """Empreinte (SHA-256, 16 premiers caractères) du contenu utile d'un type ou d'un style."""
    brut = json.dumps(nettoyer(obj), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(brut.encode("utf-8")).hexdigest()[:16]


def _ecrire(chemin: Path, obj: dict) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_suffix(chemin.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, chemin)


def _chaines(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _chaines(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _chaines(v)


def _polices(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).startswith("police") and isinstance(v, str) and v:
                yield v
            else:
                yield from _polices(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _polices(v)


# --------------------------------------------------------------------------- stockage
def racine(pack) -> Path:
    return pack.user / DOSSIER


def dossier_de(pack, type_id: str) -> Path:
    info = pack.types_perso.get(type_id)
    if info is None:
        raise ValueError(f"« {type_id} » n'est pas un de vos types")
    return Path(info["dossier"])


def _identifiant_libre(pack, slug: str) -> str:
    """`<nom>_<code>` : le nom du type et un code calculé (6 caractères) ; jamais un identifiant déjà pris (type, style ou dossier)."""
    pris = set(pack.types) | set(pack.abstraits) | set(pack.styles) | set(pack.types_perso)
    base = (slug or "type")[:40]
    n = 0
    while True:
        code = hashlib.sha1(f"{time.time_ns()}|{base}|{n}".encode()).hexdigest()[:6]
        cand = f"{base}_{code}"
        if cand not in pris and not (racine(pack) / cand).exists():
            return cand
        n += 1


def _copier_ressources(pack, dep: dict, dest: Path) -> None:
    """Rapatrie dans le dossier du type les images et les polices (fichiers) dont il a besoin : il ne dépend plus de rien d'extérieur."""
    for rel in dep["images"]:
        src = pack.abspath(rel)
        if src is not None and src.is_file():
            cible = dest / "images" / rel
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, cible)
    voulues = set(dep["polices"])
    if not voulues:
        return
    from ..pack import _loaded_fonts
    for base in (pack.dir, pack.user):
        if base is None or not (base / "polices").is_dir():
            continue
        for f in (base / "polices").rglob("*"):
            if f.is_file() and voulues & set(_loaded_fonts.get(str(f), [])):
                cible = dest / "polices" / f.relative_to(base / "polices")
                cible.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, cible)


def rapatrier_images(pack, obj, dest: Path) -> list[str]:
    """Copie dans `dest/images` les images (chemins relatifs au dossier d'images) citées dans `obj` qu'on sait retrouver ; renvoie celles copiées."""
    faits = []
    for s in sorted(set(_chaines(nettoyer(obj)))):
        if len(s) < 200 and "\n" not in s and s.lower().endswith(IMG_EXTS):
            cible = dest / "images" / s
            src = pack.abspath(s)
            if src is not None and src.is_file() and not cible.exists():
                cible.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, cible)
                faits.append(s)
    return faits


# --------------------------------------------------------------------------- modifier le modèle (mode éditeur)
def _lire(chemin: Path) -> dict:
    return json_sur.loads(chemin.read_text(encoding="utf-8"))


def _nom_image_libre(dossier: Path, base: str) -> str:
    """`<base>_<n>` avec le plus petit n dont aucune image n'existe déjà dans le dossier du type (jamais d'écrasement, même nom à chaque lancement)."""
    from ..recettes import DOSSIER_IMAGES
    dest = dossier / "images" / DOSSIER_IMAGES
    n = 1
    while dest.is_dir() and any(dest.glob(f"{base}_{n}.*")):
        n += 1
    return f"{base}_{n}"


def fichiers_slug(texte: str) -> str:
    from ..fichiers import nom_sur
    return nom_sur(texte, "bloc")
