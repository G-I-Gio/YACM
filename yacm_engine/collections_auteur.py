"""Collections d'un pack : les créer, régler (nom, description, « Autre… », droits) et en modifier les entrées, pour l'auteur d'un pack INSTALLÉ par l'utilisateur.

Contrairement à `collections_edition` (les écarts de l'utilisateur, jamais le pack), ces opérations écrivent dans le pack lui-même (`collections/<id>.json`, images dans
`images/COLLECTIONS/<id>/`) et ne sont soumises à aucun droit. Un pack livré avec YACM n'est pas modifiable ; une réinstallation du pack remplace ces fichiers.
Les fonctions d'entrée (`ajouter`, `modifier`, `supprimer`, `dupliquer`, `deplacer`) ont les signatures de `collections_edition` : la fenêtre d'une collection s'en sert au choix."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from . import collections_pack as cp
from .collections_edition import _slug
from .i18n import tr
from .pack import IMG_EXTS


def modifiable(pack) -> bool:
    """Le pack est-il un pack installé par l'utilisateur (`USERDATA/PACKS`) ? Seuls ceux-là se modifient."""
    if not pack.user:
        return False
    installes = (Path(pack.user).parent.parent / "PACKS").resolve()
    return Path(pack.dir).resolve().parent == installes


def lecteurs(pack, cid: str) -> list[tuple[str, str]]:
    """Les éléments (type, nom de l'élément) des types du pack qui lisent la collection `cid`."""
    out = []
    for tid, t in sorted(pack.types.items()):
        for iid, inst in ((t or {}).get("graphe") or {}).items():
            jeton = ((inst or {}).get("entrees") or {}).get("options")
            if isinstance(jeton, str) and jeton.startswith("$collections.") and cp.lire_jeton(jeton)[0] == cid:
                out.append((tid, str(inst.get("nom") or iid)))
    return out


def _fichier(pack, cid: str) -> Path:
    if not modifiable(pack):
        raise ValueError(tr("ce pack est livré avec YACM : ses collections ne se modifient pas"))
    if not isinstance(cid, str) or not re.fullmatch(r"[A-Za-z0-9_\-]+", cid):          # l'identifiant devient un nom de fichier : jamais de chemin
        raise ValueError(tr("identifiant de collection invalide : {c}", c=cid))
    return Path(pack.dir) / cp.DOSSIER / f"{cid}.json"


def _lire(pack, cid: str) -> dict:
    f = _fichier(pack, cid)
    if cid not in pack.collections_def or not f.is_file():
        raise ValueError(tr("collection inconnue : {c}", c=cid))
    obj = json.loads(f.read_text(encoding="utf-8"))
    obj.setdefault("entrees", [])
    return obj


def _ecrire(pack, cid: str, obj: dict) -> None:
    f = _fichier(pack, cid)
    cp._valider(obj, cid)                                                      # une collection invalide n'est jamais écrite
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(f)
    pack.collections_def = cp.charger(pack)
    pack.oublier_collections()


# ------------------------------------------------------------------ la collection
def creer_collection(pack, nom: str, description: str = "", autre: str = "", droits: dict | None = None) -> str:
    """Nouvelle collection vide ; renvoie son identifiant (tiré du nom, unique dans le pack)."""
    nom = (nom or "").strip()
    if not nom:
        raise ValueError(tr("la collection doit avoir un nom"))
    base = _slug(nom)
    cid, k = base, 2
    while cid in pack.collections_def or (_fichier(pack, cid)).exists():
        cid, k = f"{base}_{k}", k + 1
    obj = {"nom": nom, "description": description.strip(), "autre": autre.strip(), "droits": {d: (droits or {}).get(d, True) is not False for d in cp.DROITS}, "entrees": []}
    _ecrire(pack, cid, obj)
    return cid


def reglages_collection(pack, cid: str, nom: str | None = None, description: str | None = None, autre: str | None = None, droits: dict | None = None) -> None:
    """Change le nom, la description, le choix « Autre… » (vide : aucun) et/ou les droits de l'utilisateur ; un réglage à None est ignoré."""
    obj = _lire(pack, cid)
    if nom is not None:
        if not nom.strip():
            raise ValueError(tr("la collection doit avoir un nom"))
        obj["nom"] = nom.strip()
    if description is not None:
        obj["description"] = description.strip()
    if autre is not None:
        obj["autre"] = autre.strip()
    if droits is not None:
        obj["droits"] = {d: bool(droits.get(d, True)) for d in cp.DROITS}
    _ecrire(pack, cid, obj)


def supprimer_collection(pack, cid: str) -> None:
    """Supprime la collection du pack ; refusée si un élément d'un type la lit (les écarts de l'utilisateur restent sur son disque)."""
    obj_fichier = _fichier(pack, cid)
    lus = lecteurs(pack, cid)
    if lus:
        raise ValueError(tr("cette collection est lue par {n} élément(s) (par exemple « {e} » du type {t}) : changez-les d'abord", n=len(lus), e=lus[0][1], t=lus[0][0]))
    if not obj_fichier.is_file():
        raise ValueError(tr("collection inconnue : {c}", c=cid))
    obj_fichier.unlink()
    pack.collections_def = cp.charger(pack)
    pack.oublier_collections()


# ------------------------------------------------------------------ ses entrées (signatures de `collections_edition`)
def _valeur(obj: dict, libelle: str) -> str:
    pris = {e["valeur"] for e in obj["entrees"]} | {cp.VALEUR_AUTRE}
    base = _slug(libelle)
    v, k = base, 2
    while v in pris:
        v, k = f"{base}_{k}", k + 1
    return v


def _image(pack, cid: str, valeur: str, source) -> str:
    src = Path(source)
    if src.suffix.lower() not in IMG_EXTS or not src.is_file():
        raise ValueError(tr("image illisible ou format non pris en charge : {f}", f=src.name))
    dossier = Path(pack.dir) / "images" / cp.DOSSIER_IMAGES / cid
    dossier.mkdir(parents=True, exist_ok=True)
    k = 1
    while (dossier / f"{valeur}-{k}{src.suffix.lower()}").exists():
        k += 1
    dest = dossier / f"{valeur}-{k}{src.suffix.lower()}"
    shutil.copyfile(src, dest)
    return f"{cp.DOSSIER_IMAGES}/{cid}/{dest.name}"


def _effacer_image(pack, obj: dict, rel) -> None:
    """Efface l'image `rel` si elle est dans le dossier de la collection et qu'aucune entrée ne l'utilise plus."""
    if rel and not any(e.get("image") == rel for e in obj["entrees"]):
        f = Path(pack.dir) / "images" / rel
        if f.is_file() and cp.DOSSIER_IMAGES in f.parts:
            f.unlink()


def ajouter(pack, cid: str, libelle: str, texte: str | None = None, image=None) -> str:
    """Nouvelle entrée du pack ; renvoie sa valeur (tirée du nom, stable : les cartes la gardent)."""
    obj = _lire(pack, cid)
    libelle = (libelle or "").strip()
    if not libelle:
        raise ValueError(tr("l'entrée doit avoir un nom"))
    valeur = _valeur(obj, libelle)
    e = {"valeur": valeur, "libelle": libelle}
    if texte and texte.strip() and texte.strip() != libelle:
        e["texte"] = texte.strip()
    if image:
        e["image"] = _image(pack, cid, valeur, image)
    obj["entrees"].append(e)
    _ecrire(pack, cid, obj)
    return valeur


def _trouver(obj: dict, valeur: str) -> dict:
    e = next((x for x in obj["entrees"] if x["valeur"] == valeur), None)
    if e is None:
        raise ValueError(tr("entrée inconnue : {v}", v=valeur))
    return e


def modifier(pack, cid: str, valeur: str, libelle: str | None = None, texte: str | None = None, image=None) -> None:
    """Change le nom, le texte (vide : le nom) et/ou l'image d'une entrée du pack ; la valeur ne change jamais."""
    obj = _lire(pack, cid)
    e = _trouver(obj, valeur)
    if libelle is not None:
        if not libelle.strip():
            raise ValueError(tr("l'entrée doit avoir un nom"))
        e["libelle"] = libelle.strip()
    if texte is not None:
        if texte.strip() and texte.strip() != e["libelle"]:
            e["texte"] = texte.strip()
        else:
            e.pop("texte", None)
    ancienne = e.get("image")
    if image:
        e["image"] = _image(pack, cid, valeur, image)
    _ecrire(pack, cid, obj)
    if image:
        _effacer_image(pack, obj, ancienne)


def supprimer(pack, cid: str, valeur: str, utilisees=()) -> None:
    """Retire l'entrée du pack. Refusée si `valeur` figure dans `utilisees` (valeurs des cartes ouvertes) : les cartes qui l'ont déjà choisie afficheraient la première entrée."""
    obj = _lire(pack, cid)
    e = _trouver(obj, valeur)
    if valeur in set(utilisees):
        raise ValueError(tr("cette entrée est utilisée par des cartes ouvertes : changez-les d'abord"))
    obj["entrees"] = [x for x in obj["entrees"] if x is not e]
    _ecrire(pack, cid, obj)
    _effacer_image(pack, obj, e.get("image"))


def dupliquer(pack, cid: str, valeur: str) -> str:
    """Copie une entrée du pack sous une nouvelle valeur, juste après elle ; renvoie la valeur de la copie."""
    obj = _lire(pack, cid)
    e = _trouver(obj, valeur)
    copie = {"valeur": _valeur(obj, e["libelle"]), "libelle": tr("{n} (copie)", n=e["libelle"])}
    if e.get("texte"):
        copie["texte"] = e["texte"]
    src = Path(pack.dir) / "images" / e["image"] if e.get("image") else None
    if src is not None and src.is_file():
        copie["image"] = _image(pack, cid, copie["valeur"], src)
    obj["entrees"].insert(obj["entrees"].index(e) + 1, copie)
    _ecrire(pack, cid, obj)
    return copie["valeur"]


def deplacer(pack, cid: str, valeur: str, sens: int) -> None:
    """Monte (`sens` = -1) ou descend (+1) l'entrée d'un cran ; sans effet aux extrémités."""
    obj = _lire(pack, cid)
    i = obj["entrees"].index(_trouver(obj, valeur))
    j = i + (-1 if sens < 0 else 1)
    if 0 <= j < len(obj["entrees"]):
        obj["entrees"][i], obj["entrees"][j] = obj["entrees"][j], obj["entrees"][i]
        _ecrire(pack, cid, obj)
