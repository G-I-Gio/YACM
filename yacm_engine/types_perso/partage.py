"""Partage d'un type personnel : export et import d'un fichier `.yacmtype`."""
from __future__ import annotations

import json
import os
import re
import shutil
import time
import zipfile
from pathlib import Path

from .. import json_sur
from .archive import FORMAT_TYPE, verifier_archive
from .fichiers import _ecrire, _identifiant_libre, _lire, dossier_de, racine


# --------------------------------------------------------------------------- partage : export / import d'un type
EXT_TYPE = ".yacmtype"


def exporter(pack, type_id: str, chemin) -> Path:
    """Écrit le type personnel (son dossier entier : type, variantes, images, polices, tables) dans un fichier `.yacmtype` (archive zip) à partager.
    Les versions de sécurité n'y sont pas. Renvoie le chemin écrit."""
    import zipfile
    d = dossier_de(pack, type_id)
    t = _lire(d / "type.json")
    chemin = Path(chemin)
    if chemin.suffix.lower() != EXT_TYPE:
        chemin = chemin.with_suffix(EXT_TYPE)
    manifeste = {"format": FORMAT_TYPE, "id": type_id, "nom": t.get("nom", type_id), "pack": pack.id, "pack_version": pack.manifest.get("version", ""),
                 "exporte": time.strftime("%Y-%m-%d %H:%M")}
    tmp = chemin.with_suffix(chemin.suffix + ".tmp")
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("yacm_type.json", json.dumps(manifeste, ensure_ascii=False, indent=2))
        for f in sorted(d.rglob("*")):
            if f.is_file() and not f.name.endswith(".tmp"):
                z.write(f, "type/" + f.relative_to(d).as_posix())
    os.replace(tmp, chemin)
    return chemin


def _remplacer(obj, ancien: str, nouveau: str):
    if isinstance(obj, str):
        return obj.replace(ancien, nouveau)
    if isinstance(obj, list):
        return [_remplacer(v, ancien, nouveau) for v in obj]
    if isinstance(obj, dict):
        return {_remplacer(k, ancien, nouveau): _remplacer(v, ancien, nouveau) for k, v in obj.items()}
    return obj


def _nettoyer_imports_interrompus(pack, age_s: float = 3600) -> None:
    """Supprime les dossiers `.import_*` laissés par un import interrompu (plus vieux qu'une heure : un import en cours n'est jamais touché)."""
    for d in racine(pack).glob(".import_*"):
        if d.is_dir() and time.time() - d.stat().st_mtime > age_s:
            shutil.rmtree(d, ignore_errors=True)


def _extraire(z, noms: list, tmp: Path, ancien: str, nid: str, fiche: dict) -> None:
    """Écrit les fichiers de l'archive dans `tmp`, avec le nouvel identifiant si celui d'origine n'a pas pu être gardé."""
    for n in noms:
        rel = n[len("type/"):]
        dest = tmp / (rel.replace(ancien, nid) if rel.startswith("styles/") else rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        brut = z.read(n)
        if dest.suffix.lower() != ".json":
            dest.write_bytes(brut)
            continue
        try:
            obj = _remplacer(json_sur.loads(brut.decode("utf-8")), ancien, nid)
        except ValueError as exc:
            raise ValueError(f"{n} illisible") from exc
        if rel == "type.json":
            obj["id"] = nid
            obj.setdefault("perso", {})["importe"] = fiche
        _ecrire(dest, obj)


def _choisir_identifiant(pack, ancien: str) -> str:
    """L'identifiant d'origine s'il est libre (les cartes d'un deck le citent), sinon un identifiant neuf."""
    pris = set(pack.types) | set(pack.abstraits) | set(pack.styles) | set(pack.types_perso)
    if ancien not in pris and not (racine(pack) / ancien).exists():
        return ancien
    return _identifiant_libre(pack, re.sub(r"_[0-9a-f]{6}$", "", ancien) or "type")


def importer(pack, chemin) -> str:
    """Ajoute à vos types celui d'un fichier `.yacmtype` et renvoie son identifiant : celui d'origine s'il est libre (les decks qui citent le type retrouvent leurs cartes), un identifiant neuf sinon ; un import ne remplace jamais rien.
    L'archive est vérifiée avant toute écriture (chemins, extensions, taille, JSON) ; un type qui ne peut pas servir ici (autre pack, nœud absent…) est refusé avec ses raisons."""
    if pack.user is None:
        raise ValueError("pas de dossier utilisateur pour ce pack")
    try:
        z = zipfile.ZipFile(chemin)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ValueError(f"fichier illisible : {exc}") from exc
    with z:
        man, noms, t, ancien = verifier_archive(z)
        nid = _choisir_identifiant(pack, ancien)
        racine(pack).mkdir(parents=True, exist_ok=True)
        _nettoyer_imports_interrompus(pack)
        tmp = racine(pack) / f".import_{nid}"
        shutil.rmtree(tmp, ignore_errors=True)
        fiche = {"date": time.strftime("%Y-%m-%d %H:%M"), "nom": t.get("nom", ancien), "pack": man.get("pack", "")}
        try:
            _extraire(z, noms, tmp, ancien, nid, fiche)
            os.replace(tmp, racine(pack) / nid)
        except (OSError, ValueError):
            shutil.rmtree(tmp, ignore_errors=True)
            raise
    pack.reload()
    info = pack.types_perso.get(nid)
    if info is None or info.get("etat") != "ok":
        raisons = "; ".join((info or pack.types_indisponibles.get(nid) or {}).get("raisons") or ["type inutilisable"])
        shutil.rmtree(racine(pack) / nid, ignore_errors=True)
        pack.reload()
        raise ValueError(f"ce type ne peut pas servir ici : {raisons}")
    return nid
