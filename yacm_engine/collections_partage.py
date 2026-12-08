"""Partager les entrées de l'utilisateur d'une collection : un fichier `.yacmlib` (zip) à exporter puis importer sur une autre installation du même pack.

    bibliotheque.json   {"format": 1, "collection": id, "pack": {id, version}, "ajouts": [...], "surcharges": {...}, "masques": [...], "ordre": [...]}
    images/COLLECTIONS/<id>/…   les images de ces entrées

Import : le pack doit être le même et avoir la collection ; rien de ce que l'on a déjà n'est remplacé (une entrée de même `valeur` est ignorée) ; les images sont
copiées sous un nom neuf ; l'archive est vérifiée avant toute écriture (limites de taille, chemins, extensions)."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from . import json_sur
from . import collections_edition as ce, collections_pack as cp, fichiers
from .i18n import tr

EXT = ".yacmlib"
CONTENU = "bibliotheque.json"
FORMAT = 1
IMG_EXTS = (".png", ".webp", ".jpg", ".jpeg", ".bmp")


def exporter(pack, cid: str, chemin) -> Path:
    """Écrit les écarts de l'utilisateur de la collection (ajouts, surcharges, masques, ordre) et leurs images dans `chemin`. ValueError s'il n'y a rien à partager."""
    if pack.collection(cid) is None:
        raise ValueError(tr("collection inconnue : {c}", c=cid))
    delta = cp.lire_delta(pack, cid)
    if not any(delta.values()):
        raise ValueError(tr("rien à exporter : vous n'avez rien ajouté ni modifié dans cette collection"))
    images = {e["image"] for e in delta["ajouts"] if e.get("image")}
    contenu = {"format": FORMAT, "collection": cid, "pack": {"id": pack.id, "version": pack.manifest.get("version", "")}, **delta}
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(CONTENU, json.dumps(contenu, ensure_ascii=False, indent=2))
        for rel in sorted(images):
            f = pack.abspath(rel)
            if f is not None and f.is_file():
                zf.write(f, f"images/{rel}")
    return chemin


def _lire(zf: zipfile.ZipFile, pack) -> dict:
    fichiers.check_zip_limits(zf)
    try:
        brut = json_sur.loads(zf.read(CONTENU))
    except (KeyError, ValueError) as exc:
        raise ValueError(tr("ce fichier n'est pas une collection YACM exportée")) from exc
    if not isinstance(brut, dict) or brut.get("format") != FORMAT:
        raise ValueError(tr("format de collection non reconnu"))
    if (brut.get("pack") or {}).get("id") != pack.id:
        raise ValueError(tr("cette collection est celle du pack « {p} » : ouvrez ce pack pour l'importer", p=(brut.get("pack") or {}).get("id", "?")))
    if pack.collection(brut.get("collection")) is None:
        raise ValueError(tr("ce pack n'a pas la collection « {c} »", c=brut.get("collection")))
    return brut


def _image(zf: zipfile.ZipFile, pack, cid: str, valeur: str, rel) -> str | None:
    """Copie l'image `rel` de l'archive dans les images de l'utilisateur (nom neuf) ; renvoie son chemin relatif, ou None si elle manque ou n'est pas acceptable."""
    parts = Path(str(rel)).parts
    nom = f"images/{rel}"
    if len(parts) != 3 or parts[:2] != (cp.DOSSIER_IMAGES, cid) or Path(rel).suffix.lower() not in IMG_EXTS or nom not in zf.namelist():
        return None
    tmp = Path(pack.user) / "images" / cp.DOSSIER_IMAGES / cid / f".import{Path(rel).suffix.lower()}"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_bytes(zf.read(nom))
    try:
        return ce._copier_image(pack, cid, valeur, tmp)
    finally:
        tmp.unlink(missing_ok=True)


def _ajouts(zf, pack, cid: str, brut: dict, delta: dict, pris: set) -> tuple[int, int]:
    ajoutees = ignorees = 0
    for a in brut.get("ajouts") or []:
        v = str(a.get("valeur") or "")
        if not v or v in pris or v == cp.VALEUR_AUTRE or not str(a.get("libelle") or "").strip():
            ignorees += 1
            continue
        e = {"valeur": v, "libelle": str(a["libelle"]).strip(), **({"texte": str(a["texte"])} if a.get("texte") else {})}
        if a.get("image"):
            e["image"] = _image(zf, pack, cid, v, a["image"]) or None
        delta["ajouts"].append({k: x for k, x in e.items() if x})
        pris.add(v)
        ajoutees += 1
    return ajoutees, ignorees


def _surcharges(brut: dict, base: dict, delta: dict) -> int:
    """Reprend le nom et le texte modifiés des entrées du pack que l'on n'a pas modifiées soi-même (les images modifiées ne sont pas reprises) ; renvoie leur nombre."""
    n = 0
    connues = {e["valeur"] for e in base["entrees"]}
    for v, s in (brut.get("surcharges") or {}).items():
        champs = {k: str(x) for k, x in s.items() if k in ("libelle", "texte") and x} if isinstance(s, dict) else {}
        if champs and base["droits"]["modifier"] and v in connues and v not in delta["surcharges"]:
            delta["surcharges"][v] = champs
            n += 1
    return n


def importer(pack, chemin) -> dict:
    """Reprend les entrées d'un `.yacmlib` ; renvoie {"collection", "ajoutees", "ignorees", "modifiees"}. ValueError (rien n'est écrit) si le fichier est refusé."""
    with zipfile.ZipFile(chemin) as zf:
        brut = _lire(zf, pack)
        cid = brut["collection"]
        base, delta = ce._contexte(pack, cid)
        pris = {o["valeur"] for o in pack.collection(cid)["entrees"]}
        ajoutees, ignorees = (_ajouts(zf, pack, cid, brut, delta, pris) if base["droits"]["ajouter"] else (0, len(brut.get("ajouts") or [])))
    modifiees = _surcharges(brut, base, delta)
    if base["droits"]["masquer"]:
        delta["masques"] += [str(m) for m in brut.get("masques") or [] if str(m) in pris and str(m) not in delta["masques"]]
    cp.ecrire_delta(pack, cid, delta)
    return {"collection": cid, "ajoutees": ajoutees, "ignorees": ignorees, "modifiees": modifiees}
