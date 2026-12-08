"""Contrôle des archives `.yacmtype` (partage d'un type personnel) : tout est vérifié avant la moindre écriture sur le disque."""
from __future__ import annotations

import re
from pathlib import Path

from .. import json_sur
from .fichiers import IMG_EXTS


FORMAT_TYPE = 1
_EXT_OK = {".json", ".ttf", ".otf", *IMG_EXTS}
_MAX_FICHIERS, _MAX_OCTETS = 3000, 400 * 1024 * 1024


def _fichiers_du_type(infos) -> list:
    """Noms des fichiers du type dans l'archive ; refuse tout chemin, toute extension ou tout dossier douteux."""
    noms = []
    for i in infos:
        n = i.filename
        if n == "yacm_type.json":
            continue
        p = Path(n)
        if not n.startswith("type/") or p.is_absolute() or ".." in p.parts or "\\" in n or p.suffix.lower() not in _EXT_OK:
            raise ValueError(f"fichier non autorisé dans l'archive : {n}")
        noms.append(n)
    if "type/type.json" not in noms:
        raise ValueError("type/type.json absent de l'archive")
    return noms


def _lire_json(z, nom: str, erreur: str):
    try:
        return json_sur.loads(z.read(nom).decode("utf-8"))
    except (KeyError, ValueError) as exc:
        raise ValueError(erreur) from exc


def verifier_archive(z) -> tuple:
    """Contrôle une archive `.yacmtype` avant toute écriture : renvoie (manifeste, fichiers du type, type.json, identifiant d'origine)."""
    infos = [i for i in z.infolist() if not i.is_dir()]
    if len(infos) > _MAX_FICHIERS or sum(i.file_size for i in infos) > _MAX_OCTETS:
        raise ValueError("archive trop volumineuse")
    man = _lire_json(z, "yacm_type.json", "ce fichier n'est pas un type YACM (yacm_type.json absent ou illisible)")
    if not isinstance(man, dict) or man.get("format") != FORMAT_TYPE:
        raise ValueError(f"format de type non géré ({man.get('format') if isinstance(man, dict) else '?'}) : mettez YACM à jour")
    noms = _fichiers_du_type(infos)
    t = _lire_json(z, "type/type.json", "type.json illisible")
    ancien = t.get("id") if isinstance(t, dict) else None
    if not isinstance(ancien, str) or not re.fullmatch(r"[A-Za-z0-9_\-]{1,80}", ancien) or not isinstance(t.get("graphe"), dict):
        raise ValueError("type.json invalide (identifiant ou graphe)")
    return man, noms, t, ancien
