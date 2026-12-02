"""Versions de sécurité d'un type personnel, et repli d'une carte dont le type est inutilisable."""
from __future__ import annotations

import hashlib
import os
import shutil
import time
from pathlib import Path

from .fichiers import dossier_de, fichiers_slug


# --------------------------------------------------------------------------- versions de sécurité
VERSIONS = "versions_types"          # à côté de `types_perso/`, jamais dedans : une version n'est ni chargée comme un type ni embarquée dans un deck
GARDER = 10


def dossier_versions(pack, type_id: str) -> Path:
    return pack.user / VERSIONS / type_id


def _empreinte_dossier(d: Path) -> str:
    h = hashlib.sha1()
    for f in sorted(d.rglob("*")):
        if f.is_file():
            h.update(str(f.relative_to(d)).replace(os.sep, "/").encode())
            h.update(f.read_bytes())
    return h.hexdigest()


def versions(pack, type_id: str) -> list[dict]:
    """Versions de sécurité du type, de la plus récente à la plus ancienne : {nom, date, motif, chemin}."""
    base = dossier_versions(pack, type_id)
    if not base.is_dir():
        return []
    out = []
    for d in sorted((x for x in base.iterdir() if x.is_dir() and not x.name.startswith(".")), key=lambda x: x.name, reverse=True):
        stamp, _, motif = d.name.partition("_")
        try:
            date = time.strftime("%d/%m/%Y %H:%M:%S", time.strptime(stamp[:15], "%Y%m%d-%H%M%S"))
        except ValueError:
            date = stamp
        out.append({"nom": d.name, "date": date, "motif": motif.replace("-", " ").strip(), "chemin": d})
    return out


def sauvegarder(pack, type_id: str, motif: str = "") -> str | None:
    """Copie le dossier du type dans les versions de sécurité (les 10 dernières sont gardées) ; renvoie le nom de la version, ou None si rien n'a changé
    depuis la précédente. À appeler AVANT tout changement de structure."""
    src = dossier_de(pack, type_id)
    if not src.is_dir():
        return None
    base = dossier_versions(pack, type_id)
    anciennes = versions(pack, type_id)
    if anciennes and _empreinte_dossier(anciennes[0]["chemin"]) == _empreinte_dossier(src):
        return None
    slug = fichiers_slug(motif or "version")[:40].replace("_", "-")
    def _horodatage() -> str:                     # au millième : l'ordre alphabétique des noms est l'ordre chronologique, même dans la même seconde
        t = time.time()
        return f"{time.strftime('%Y%m%d-%H%M%S', time.localtime(t))}{int(t * 1000) % 1000:03d}"
    nom = f"{_horodatage()}_{slug}"
    while (base / nom).exists():
        nom = f"{_horodatage()}_{slug}"
        time.sleep(0.002)
    base.mkdir(parents=True, exist_ok=True)
    tmp = base / f".en_cours_{nom}"
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(src, tmp)
    tmp.rename(base / nom)
    for v in versions(pack, type_id)[GARDER:]:
        shutil.rmtree(v["chemin"], ignore_errors=True)
    return nom


def restaurer(pack, type_id: str, nom_version: str) -> None:
    """Remet le type dans l'état d'une version de sécurité. L'état actuel est d'abord gardé comme version (« avant restauration »), donc rien n'est perdu."""
    v = next((x for x in versions(pack, type_id) if x["nom"] == nom_version), None)
    if v is None:
        raise ValueError("version introuvable")
    dest = dossier_de(pack, type_id)
    base = dossier_versions(pack, type_id)
    tmp, ancien = base / ".restauration", base / ".ancien"
    for d in (tmp, ancien):
        shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(v["chemin"], tmp)                         # d'abord : la sauvegarde de l'état actuel peut faire tourner (et effacer) la plus ancienne version
    sauvegarder(pack, type_id, "avant restauration")
    dest.rename(ancien)
    try:
        tmp.rename(dest)
    except OSError:
        ancien.rename(dest)                                  # échec : l'état d'avant revient
        raise
    shutil.rmtree(ancien, ignore_errors=True)
    pack.reload()


# --------------------------------------------------------------------------- repli des cartes
def repli(pack, card: dict) -> dict:
    """Carte d'un type personnel mis de côté : renvoyée sur le type (et le style) d'origine s'ils existent dans ce pack, sinon telle quelle."""
    info = pack.types_indisponibles.get(card.get("type"))
    if not info or info["origine_type"] not in pack.types:
        return card
    out = {**card, "type": info["origine_type"]}
    corr = info["styles"]
    so = card.get("style_origine")
    if isinstance(so, dict) and so.get("id") in corr:
        out["style_origine"] = {**so, "id": corr[so["id"]]}
    if card.get("variante") in corr:
        out["variante"] = corr[card["variante"]]
    return out
