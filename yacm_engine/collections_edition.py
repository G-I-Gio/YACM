"""Modifier une collection depuis l'application : ajouter, renommer, changer l'image, dupliquer, masquer, supprimer, restaurer, réordonner.

Tout s'écrit dans les écarts de l'utilisateur (`collections_pack.ecrire_delta`) : les fichiers du pack ne sont jamais touchés, « restaurer » retire simplement l'écart.
Chaque opération respecte les `droits` de la collection et lève `ValueError` (message lisible) si elle est refusée."""
from __future__ import annotations

import re
import secrets
import shutil
import unicodedata
from pathlib import Path

from . import collections_pack as cp
from .i18n import tr
from .pack import IMG_EXTS


def _contexte(pack, cid: str) -> tuple[dict, dict]:
    base = pack.collections_def.get(cid)
    if base is None:
        raise ValueError(tr("collection inconnue : {c}", c=cid))
    if not pack.user:
        raise ValueError(tr("aucun dossier utilisateur pour ce pack"))
    return base, cp.lire_delta(pack, cid)


def _droit(base: dict, nom: str, message: str) -> None:
    if not base["droits"][nom]:
        raise ValueError(message)


def _courante(pack, cid: str, valeur: str) -> dict:
    """L'entrée fusionnée `valeur` (ValueError si elle n'existe pas)."""
    for o in cp.resoudre(pack, cid)["entrees"]:
        if o["valeur"] == valeur and not o.get("libre"):
            return o
    raise ValueError(tr("entrée inconnue : {v}", v=valeur))


def _slug(texte: str) -> str:
    s = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_") or "entree"


def _valeur_libre(pack, cid: str, libelle: str) -> str:
    pris = {o["valeur"] for o in cp.resoudre(pack, cid)["entrees"]} | {cp.VALEUR_AUTRE}
    while True:
        v = f"perso_{_slug(libelle)}_{secrets.token_hex(3)}"            # un suffixe au hasard : deux installations n'attribuent presque jamais la même valeur, ce qui compte quand un fichier voyage
        if v not in pris:
            return v


def _copier_image(pack, cid: str, valeur: str, source) -> str:
    """Copie `source` dans les images de l'utilisateur (`COLLECTIONS/<id>/`) sous un nom neuf ; renvoie son chemin relatif."""
    src = Path(source)
    if src.suffix.lower() not in IMG_EXTS or not src.is_file():
        raise ValueError(tr("image illisible ou format non pris en charge : {f}", f=src.name))
    dossier = Path(pack.user) / "images" / cp.DOSSIER_IMAGES / cid
    dossier.mkdir(parents=True, exist_ok=True)
    k = 1
    while (dossier / f"{valeur}-{k}{src.suffix.lower()}").exists():
        k += 1
    dest = dossier / f"{valeur}-{k}{src.suffix.lower()}"
    shutil.copyfile(src, dest)
    return f"{cp.DOSSIER_IMAGES}/{cid}/{dest.name}"


def _effacer_image(pack, rel) -> None:
    """Retire une image que l'utilisateur avait copiée (jamais un fichier du pack)."""
    if rel and str(rel).startswith(f"{cp.DOSSIER_IMAGES}/") and pack.user:
        f = Path(pack.user) / "images" / rel
        if f.is_file() and ".." not in Path(rel).parts:
            f.unlink()


def _ordre_complet(pack, cid: str, delta: dict) -> list[str]:
    return [o["valeur"] for o in cp.resoudre(pack, cid)["entrees"] if not o.get("libre")]


def ajouter(pack, cid: str, libelle: str, texte: str | None = None, image=None) -> str:
    """Nouvelle entrée de l'utilisateur ; renvoie sa valeur."""
    base, delta = _contexte(pack, cid)
    _droit(base, "ajouter", tr("cette collection n'accepte pas de nouvelle entrée"))
    libelle = (libelle or "").strip()
    if not libelle:
        raise ValueError(tr("l'entrée doit avoir un nom"))
    valeur = _valeur_libre(pack, cid, libelle)
    entree = {"valeur": valeur, "libelle": libelle}
    if texte is not None and texte.strip() and texte.strip() != libelle:
        entree["texte"] = texte.strip()
    if image:
        entree["image"] = _copier_image(pack, cid, valeur, image)
    delta["ajouts"].append(entree)
    delta["ordre"] = _ordre_complet(pack, cid, delta) + [valeur] if delta["ordre"] else []
    cp.ecrire_delta(pack, cid, delta)
    return valeur


def _modifier_ajout(pack, cid: str, delta: dict, valeur: str, champs: dict) -> None:
    a = next(x for x in delta["ajouts"] if x["valeur"] == valeur)
    for k, v in champs.items():
        if k == "image":
            _effacer_image(pack, a.get("image"))
            a["image"] = _copier_image(pack, cid, valeur, v)
        elif v:
            a[k] = v
        else:
            a.pop(k, None)


def _modifier_surcharge(pack, cid: str, base: dict, delta: dict, valeur: str, champs: dict) -> None:
    _droit(base, "modifier", tr("cette collection ne permet pas de modifier ses entrées"))
    ref = next(e for e in base["entrees"] if e["valeur"] == valeur)
    s = delta["surcharges"].setdefault(valeur, {})
    for k, v in champs.items():
        if k == "image":
            _effacer_image(pack, s.get("image"))
            s["image"] = _copier_image(pack, cid, valeur, v)
        elif v and v != ref.get(k, ref["libelle"] if k == "texte" else None):
            s[k] = v
        else:
            s.pop(k, None)
    if not s:
        delta["surcharges"].pop(valeur, None)


def modifier(pack, cid: str, valeur: str, libelle: str | None = None, texte: str | None = None, image=None) -> None:
    """Change le nom, le texte ou l'image d'une entrée. Une entrée du pack reçoit une surcharge (qu'on peut retirer avec `restaurer`) ; une entrée de l'utilisateur est modifiée."""
    base, delta = _contexte(pack, cid)
    if _courante(pack, cid, valeur)["origine"] == "fichier":
        raise ValueError(tr("entrée venue d'un fichier : dupliquez-la pour en faire la vôtre, puis modifiez-la"))
    champs = {}
    if libelle is not None:
        if not libelle.strip():
            raise ValueError(tr("l'entrée doit avoir un nom"))
        champs["libelle"] = libelle.strip()
    if texte is not None:
        champs["texte"] = texte.strip()
    if image:
        champs["image"] = image
    if any(a["valeur"] == valeur for a in delta["ajouts"]):
        _modifier_ajout(pack, cid, delta, valeur, champs)
    else:
        _modifier_surcharge(pack, cid, base, delta, valeur, champs)
    cp.ecrire_delta(pack, cid, delta)


def masquer(pack, cid: str, valeur: str, masque: bool = True) -> None:
    """Retire (ou remet) l'entrée des listes de choix. Les cartes qui l'utilisent la gardent."""
    base, delta = _contexte(pack, cid)
    _droit(base, "masquer", tr("cette collection ne permet pas de masquer ses entrées"))
    _courante(pack, cid, valeur)
    delta["masques"] = [m for m in delta["masques"] if m != valeur] + ([valeur] if masque else [])
    cp.ecrire_delta(pack, cid, delta)


def supprimer(pack, cid: str, valeur: str, utilisees=()) -> None:
    """Supprime une entrée de l'utilisateur (jamais une entrée du pack : on la masque). Refusée si `valeur` figure dans `utilisees` (valeurs des cartes ouvertes)."""
    base, delta = _contexte(pack, cid)
    _droit(base, "supprimer", tr("cette collection ne permet pas de supprimer ses entrées"))
    a = next((x for x in delta["ajouts"] if x["valeur"] == valeur), None)
    if a is None:
        raise ValueError(tr("seule une entrée ajoutée par vous peut être supprimée (une entrée du pack se masque)"))
    if valeur in set(utilisees):
        raise ValueError(tr("cette entrée est utilisée par des cartes ouvertes : masquez-la plutôt"))
    _effacer_image(pack, a.get("image"))
    delta["ajouts"] = [x for x in delta["ajouts"] if x["valeur"] != valeur]
    delta["masques"] = [m for m in delta["masques"] if m != valeur]
    delta["ordre"] = [o for o in delta["ordre"] if o != valeur]
    cp.ecrire_delta(pack, cid, delta)


def restaurer(pack, cid: str, valeur: str) -> None:
    """Rend à une entrée du pack ses valeurs d'origine (nom, texte, image) et la remet dans les listes."""
    _, delta = _contexte(pack, cid)
    _effacer_image(pack, (delta["surcharges"].pop(valeur, None) or {}).get("image"))
    delta["masques"] = [m for m in delta["masques"] if m != valeur]
    cp.ecrire_delta(pack, cid, delta)


def dupliquer(pack, cid: str, valeur: str) -> str:
    """Copie une entrée (pack ou utilisateur) en une entrée de l'utilisateur, nommée « … (copie) » ; renvoie sa valeur."""
    base, delta = _contexte(pack, cid)
    _droit(base, "ajouter", tr("cette collection n'accepte pas de nouvelle entrée"))
    o = _courante(pack, cid, valeur)
    nouveau = _valeur_libre(pack, cid, o["libelle"])
    entree = {"valeur": nouveau, "libelle": tr("{n} (copie)", n=o["libelle"])}
    if o.get("texte") and o["texte"] != o["libelle"]:
        entree["texte"] = o["texte"]
    if o.get("image"):
        src = pack.abspath(o["image"])
        if src is not None and src.is_file():
            entree["image"] = _copier_image(pack, cid, nouveau, src)
    delta["ajouts"].append(entree)
    ordre = _ordre_complet(pack, cid, delta)
    i = ordre.index(valeur) + 1
    delta["ordre"] = ordre[:i] + [nouveau] + ordre[i:]
    cp.ecrire_delta(pack, cid, delta)
    return nouveau


def adopter(pack, cid: str, valeurs=None) -> int:
    """Reprend dans les entrées de l'utilisateur celles que le fichier ouvert apporte (`valeurs` : lesquelles, toutes par défaut), sous la MÊME valeur : les cartes du fichier
    gardent leur choix et l'entrée reste là quand le fichier est fermé. Renvoie le nombre d'entrées reprises (celles de l'utilisateur ne sont pas touchées)."""
    base, delta = _contexte(pack, cid)
    _droit(base, "ajouter", tr("cette collection n'accepte pas de nouvelle entrée"))
    choisies = [o for o in pack.collection(cid)["entrees"] if o.get("origine") == "fichier" and (valeurs is None or o["valeur"] in valeurs)]
    for o in choisies:
        entree = {"valeur": o["valeur"], "libelle": o["libelle"]}
        if o.get("texte") and o["texte"] != o["libelle"]:
            entree["texte"] = o["texte"]
        src = pack.abspath(o["image"]) if o.get("image") else None
        if src is not None and src.is_file():
            entree["image"] = _copier_image(pack, cid, o["valeur"], src)
        delta["ajouts"].append(entree)
    if choisies:
        cp.ecrire_delta(pack, cid, delta)
    return len(choisies)


def deplacer(pack, cid: str, valeur: str, sens: int) -> None:
    """Monte (`sens` = -1) ou descend (+1) l'entrée d'un cran ; sans effet aux extrémités."""
    base, delta = _contexte(pack, cid)
    _droit(base, "modifier", tr("cette collection ne permet pas de changer l'ordre de ses entrées"))
    ordre = _ordre_complet(pack, cid, delta)
    if valeur not in ordre:
        raise ValueError(tr("entrée inconnue : {v}", v=valeur))
    i = ordre.index(valeur)
    j = i + (1 if sens > 0 else -1)
    if 0 <= j < len(ordre):
        ordre[i], ordre[j] = ordre[j], ordre[i]
    delta["ordre"] = ordre
    cp.ecrire_delta(pack, cid, delta)
