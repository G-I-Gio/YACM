"""Collections : des listes de choix NOMMÉES, partagées par plusieurs éléments (énergies, classes, raretés…), que l'utilisateur peut enrichir sans toucher au pack.

    <pack>/collections/<id>.json                          la collection du pack (créateur du pack)
    <dossier utilisateur du pack>/collections/<id>.json   les écarts de l'utilisateur : ajouts, surcharges, masques, ordre
    <dossier utilisateur du pack>/images/COLLECTIONS/<id>/  les images ajoutées par l'utilisateur

Fichier du pack : {nom, description, autre, droits: {ajouter, modifier, masquer, supprimer}, entrees: [{valeur, libelle, image, texte}]}
  - `valeur` : identifiant stable (c'est ce que la carte garde) ; `libelle` : nom affiché ; `image` : chemin dans `images/` ; `texte` : texte affiché par une liste de
    textes (le libellé si absent). `autre` : nom d'un choix « Autre… » ajouté en fin de liste (vide ou absent : pas de choix « Autre »).
  - `droits` : ce que l'utilisateur peut faire (tout est permis si absent). `modifier` = surcharger le nom, l'image ou le texte d'une entrée du pack et changer l'ordre.

Un élément (liste d'images, liste de textes) s'y réfère par `options: "$collections.<id>"` : `Pack.token` renvoie alors la liste fusionnée (pack + écarts de l'utilisateur).
Chaque option fusionnée porte `collection` (l'identifiant), `origine` (« pack » ou « perso »), `modifie` et `masque` : une entrée masquée disparaît des listes de choix
mais reste dans la liste fusionnée, pour que les cartes qui l'utilisent gardent leur image."""
from __future__ import annotations

import json
from pathlib import Path

from .i18n import tr

DOSSIER = "collections"
DOSSIER_IMAGES = "COLLECTIONS"
VALEUR_AUTRE = "autre"
DROITS = ("ajouter", "modifier", "masquer", "supprimer")
CHAMPS = ("libelle", "texte", "image")


def _lire_json(chemin: Path):
    with open(chemin, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _droits(brut) -> dict[str, bool]:
    brut = brut if isinstance(brut, dict) else {}
    return {d: brut.get(d, True) is not False for d in DROITS}


def _entree(e, vues: set) -> dict:
    """Une entrée du pack, contrôlée : {valeur, libelle, image?, texte?}."""
    if not isinstance(e, dict) or not str(e.get("valeur") or "").strip():
        raise ValueError(tr("chaque entrée doit avoir une `valeur`"))
    valeur = str(e["valeur"])
    if valeur in vues or valeur == VALEUR_AUTRE:
        raise ValueError(tr("valeur en double ou réservée : {v}", v=valeur))
    vues.add(valeur)
    out = {"valeur": valeur, "libelle": str(e.get("libelle") or valeur)}
    for k in ("image", "texte"):
        if e.get(k) is not None:
            out[k] = str(e[k])
    return out


def _valider(obj, cid: str) -> dict:
    if not isinstance(obj, dict) or not isinstance(obj.get("entrees"), list):
        raise ValueError(tr("`entrees` (liste) attendue"))
    vues: set = set()
    autre = obj.get("autre")
    return {"id": cid, "nom": str(obj.get("nom") or cid), "description": str(obj.get("description") or ""),
            "droits": _droits(obj.get("droits")), "autre": str(autre).strip() if isinstance(autre, str) else "",
            "entrees": [_entree(e, vues) for e in obj["entrees"]]}


def charger(pack) -> dict[str, dict]:
    """Les collections déclarées par le pack ({id: définition}). Un fichier invalide est ignoré, avec un message dans `pack.errors`."""
    base = Path(pack.dir) / DOSSIER
    res: dict[str, dict] = {}
    for f in sorted(base.glob("*.json")) if base.is_dir() else []:
        try:
            res[f.stem] = _valider(_lire_json(f), f.stem)
        except (OSError, ValueError) as exc:
            pack.errors.append(tr("Collection {c} ignorée : {e}", c=f.stem, e=exc))
            continue
        for e in res[f.stem]["entrees"]:
            if e.get("image") and not (pack.abspath(e["image"]) or Path("?")).is_file():
                pack.errors.append(tr("Collection {c} : image introuvable {i!r}", c=f.stem, i=e["image"]))
    return res


# ------------------------------------------------------------------ écarts de l'utilisateur
def chemin_delta(pack, cid: str) -> Path | None:
    return Path(pack.user) / DOSSIER / f"{cid}.json" if pack.user else None


def delta_vide() -> dict:
    return {"ajouts": [], "surcharges": {}, "masques": [], "ordre": []}


def lire_delta(pack, cid: str) -> dict:
    """Les écarts de l'utilisateur pour la collection (vides si le fichier manque ou est illisible)."""
    f = chemin_delta(pack, cid)
    out = delta_vide()
    if f is None or not f.is_file():
        return out
    try:
        brut = _lire_json(f)
    except (OSError, ValueError):
        pack.errors.append(tr("Collection {c} : fichier de l'utilisateur illisible, ignoré", c=cid))
        return out
    if not isinstance(brut, dict):
        return out
    out["ajouts"] = [a for a in (brut.get("ajouts") or []) if isinstance(a, dict) and a.get("valeur")]
    out["surcharges"] = {str(k): v for k, v in (brut.get("surcharges") or {}).items() if isinstance(v, dict)}
    out["masques"] = [str(m) for m in (brut.get("masques") or [])]
    out["ordre"] = [str(o) for o in (brut.get("ordre") or [])]
    return out


def ecrire_delta(pack, cid: str, delta: dict) -> None:
    """Enregistre les écarts (ou retire le fichier s'il n'y en a plus), puis oublie la fusion en mémoire : les cartes se redessinent avec la nouvelle liste."""
    f = chemin_delta(pack, cid)
    if f is None:
        raise ValueError(tr("aucun dossier utilisateur pour ce pack"))
    if not any(delta.values()):
        f.unlink(missing_ok=True)
    else:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(delta, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(f)
    pack.oublier_collections()


# ------------------------------------------------------------------ fusion
def _option(cid: str, e: dict, origine: str, modifie: bool, masque: bool) -> dict:
    o = {"valeur": e["valeur"], "libelle": e["libelle"], "texte": e.get("texte", e["libelle"]), "pos": [0, 0],
         "collection": cid, "origine": origine, "modifie": modifie, "masque": masque}
    if e.get("image"):
        o["image"] = e["image"]
    return o


def _entrees_pack(cid: str, base: dict, delta: dict) -> list[dict]:
    droits = base["droits"]
    sur = delta["surcharges"] if droits["modifier"] else {}
    masques = set(delta["masques"]) if droits["masquer"] else set()
    out = []
    for e in base["entrees"]:
        s = {k: str(v) for k, v in (sur.get(e["valeur"]) or {}).items() if k in CHAMPS and v}
        out.append(_option(cid, {**e, **s}, "pack", bool(s), e["valeur"] in masques))
    return out


def _ajouts(cid: str, base: dict, delta: dict, pris: set) -> list[dict]:
    if not base["droits"]["ajouter"]:
        return []
    masques = set(delta["masques"]) if base["droits"]["masquer"] else set()
    out = []
    for a in delta["ajouts"]:
        v = str(a["valeur"])
        if v in pris or v == VALEUR_AUTRE:
            continue
        pris.add(v)
        e = {"valeur": v, "libelle": str(a.get("libelle") or v), **{k: str(a[k]) for k in ("image", "texte") if a.get(k)}}
        out.append(_option(cid, e, "perso", False, v in masques))
    return out


def fusionner(cid: str, base: dict, delta: dict) -> list[dict]:
    """La liste complète : entrées du pack (avec surcharges), ajouts de l'utilisateur, le tout dans l'ordre demandé, puis le choix « Autre… » s'il y en a un."""
    entrees = _entrees_pack(cid, base, delta)
    entrees += _ajouts(cid, base, delta, {o["valeur"] for o in entrees})
    rang = {v: i for i, v in enumerate(delta["ordre"])}
    entrees.sort(key=lambda o: rang.get(o["valeur"], len(rang)))              # tri stable : ce qui n'est pas dans `ordre` garde sa place, à la suite
    if base["autre"]:
        entrees.append({"valeur": VALEUR_AUTRE, "libelle": base["autre"], "libre": True, "collection": cid, "origine": "pack", "modifie": False, "masque": False})
    return entrees


def resoudre(pack, cid: str) -> dict | None:
    """La collection fusionnée : {id, nom, description, droits, autre, entrees} (None si le pack n'en a pas de ce nom). Gardée en mémoire jusqu'au prochain `oublier_collections`."""
    cache = pack._coll_cache
    if cid not in cache:
        base = pack.collections_def.get(cid)
        cache[cid] = None if base is None else {**{k: base[k] for k in ("id", "nom", "description", "droits", "autre")}, "entrees": fusionner(cid, base, lire_delta(pack, cid))}
    return cache[cid]


def visibles(options: list[dict], garder=None) -> list[dict]:
    """Les options à proposer dans une liste de choix : sans les entrées masquées, sauf `garder` (la valeur déjà choisie sur la carte)."""
    return [o for o in options if not o.get("masque") or (garder is not None and str(o.get("valeur")) == str(garder))]


class CollectionsMixin:
    """Ce que `Pack` sait des collections : leurs définitions, la fusion en mémoire, un numéro de version qui change à chaque modification."""

    def _init_collections(self) -> None:
        self.collections_def: dict[str, dict] = {}          # collections déclarées par le pack
        self._coll_cache: dict[str, dict | None] = {}       # collections fusionnées avec les écarts de l'utilisateur
        self.collections_version = 0                        # change à chaque modification : l'interface se reconstruit

    def collection(self, cid: str) -> dict | None:
        """La collection `cid` fusionnée avec les écarts de l'utilisateur, ou None."""
        return resoudre(self, cid)

    def oublier_collections(self) -> None:
        """À appeler quand les écarts d'une collection changent : la prochaine lecture refait la fusion."""
        self._coll_cache = {}
        self.collections_version += 1
