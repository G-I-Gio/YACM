"""Collections : des listes de choix NOMMÉES, partagées par plusieurs éléments (énergies, classes, raretés…), que l'utilisateur peut enrichir sans toucher au pack.

    <pack>/collections/<id>.json                                       la collection du pack (créateur du pack)
    <dossier utilisateur du pack>/collections_utilisateur/<id>.json    les écarts de l'utilisateur : ajouts, surcharges, masques, ordre
    <dossier utilisateur du pack>/images/COLLECTIONS/<id>/             les images ajoutées par l'utilisateur
    collections_fichier/<id>.json                                      instantané voyageant dans un fichier .yacmcard / .yacmdeck (voir plus bas)

Fichier du pack : {nom, description, autre, droits: {ajouter, modifier, masquer, supprimer}, entrees: [{valeur, libelle, image, texte}]}
  - `valeur` : identifiant stable (c'est ce que la carte garde) ; `libelle` : nom affiché ; `image` : chemin dans `images/` ; `texte` : texte affiché par une liste de
    textes (le libellé si absent). `autre` : nom d'un choix « Autre… » ajouté en fin de liste (vide ou absent : pas de choix « Autre »).
  - `droits` : ce que l'utilisateur peut faire (tout est permis si absent). `modifier` = surcharger le nom, l'image ou le texte d'une entrée du pack et changer l'ordre.

Un élément (liste d'images, liste de textes) s'y réfère par `options: "$collections.<id>"` : `Pack.token` renvoie alors la liste fusionnée (pack + écarts de l'utilisateur).
Chaque option fusionnée porte `collection` (l'identifiant), `origine` (« pack » ou « perso »), `modifie` et `masque` : une entrée masquée disparaît des listes de choix
mais reste dans la liste fusionnée, pour que les cartes qui l'utilisent gardent leur image.

Un fichier enregistré avec le pack embarqué emporte, pour chaque collection lue par ses cartes, un **instantané** `collections_fichier/<id>.json` : les entrées de l'utilisateur
(ajoutées ou modifiées) et celles venues d'un autre fichier. À l'ouverture : avec « Utiliser le pack du fichier », l'instantané du pack embarqué l'emporte (la carte est
exactement celle de l'auteur : c'est la façon de « figer ») ; avec « Utiliser la version installée », l'instantané d'une couche du fichier ne fait que compléter
(les entrées inconnues ici s'ajoutent, origine « fichier » ; ce qu'on a déjà gagne)."""
from __future__ import annotations

import json
import logging
from pathlib import Path

from .i18n import tr

_log = logging.getLogger("yacm")

DOSSIER = "collections"
DOSSIER_IMAGES = "COLLECTIONS"
DOSSIER_UTILISATEUR = "collections_utilisateur"
DOSSIER_FICHIER = "collections_fichier"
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
    migrer_ecarts(pack)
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
                _log.warning("collection %s : image introuvable %r (entrée %s)", f.stem, e["image"], e["valeur"])      # un avertissement : une image absente ne bloque pas l'ouverture du pack
    return res


# ------------------------------------------------------------------ écarts de l'utilisateur
def chemin_delta(pack, cid: str) -> Path | None:
    return Path(pack.user) / DOSSIER_UTILISATEUR / f"{cid}.json" if pack.user else None


def migrer_ecarts(pack) -> None:
    """Les écarts d'abord rangés dans `collections/` (même nom que les collections du pack : ils s'y confondaient dans un fichier) passent dans `collections_utilisateur/`."""
    ancien = Path(pack.user) / DOSSIER if pack.user else None
    for f in sorted(ancien.glob("*.json")) if ancien is not None and ancien.is_dir() else []:
        cible = Path(pack.user) / DOSSIER_UTILISATEUR / f.name
        cible.parent.mkdir(parents=True, exist_ok=True)
        if not cible.exists():
            f.replace(cible)
    if ancien is not None and ancien.is_dir() and not any(ancien.iterdir()):
        ancien.rmdir()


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


# ------------------------------------------------------------------ instantanés des fichiers
def _entrees_fichier(brut) -> list[dict]:
    """Entrées valides d'un instantané (liste de {valeur, libelle, image?, texte?}) ; ce qui est invalide est ignoré."""
    vues: set = set()
    out = []
    for e in brut if isinstance(brut, list) else []:
        try:
            out.append(_entree(e, vues))
        except ValueError:
            continue
    return out


def _lire_instantane(chemin: Path) -> list[dict]:
    try:
        brut = _lire_json(chemin)
    except (OSError, ValueError):
        return []
    return _entrees_fichier(brut.get("entrees") if isinstance(brut, dict) else None)


def lire_instantanes(pack, cid: str) -> tuple[list[dict], list[dict]]:
    """(entrées de l'instantané du pack embarqué : elles l'emportent, entrées des instantanés des couches du fichier : elles complètent, la couche la plus prioritaire d'abord)."""
    nom = f"{cid}.json"
    propres = _lire_instantane(Path(pack.dir) / DOSSIER_FICHIER / nom)
    couches = [e for couche in pack.layers for e in _lire_instantane(Path(couche) / DOSSIER_FICHIER / nom)]
    return propres, couches


# ------------------------------------------------------------------ fusion
def _option(cid: str, e: dict, origine: str, modifie: bool) -> dict:
    o = {"valeur": e["valeur"], "libelle": e["libelle"], "texte": e.get("texte", e["libelle"]), "pos": [0, 0],
         "collection": cid, "origine": origine, "modifie": modifie, "masque": False}
    if e.get("image"):
        o["image"] = e["image"]
    return o


def _entrees_pack(cid: str, base: dict, delta: dict) -> list[dict]:
    sur = delta["surcharges"] if base["droits"]["modifier"] else {}
    out = []
    for e in base["entrees"]:
        s = {k: str(v) for k, v in (sur.get(e["valeur"]) or {}).items() if k in CHAMPS and v}
        out.append(_option(cid, {**e, **s}, "pack", bool(s)))
    return out


def _ajouts(cid: str, base: dict, delta: dict, pris: set) -> list[dict]:
    if not base["droits"]["ajouter"]:
        return []
    out = []
    for a in delta["ajouts"]:
        v = str(a["valeur"])
        if v in pris or v == VALEUR_AUTRE:
            continue
        pris.add(v)
        e = {"valeur": v, "libelle": str(a.get("libelle") or v), **{k: str(a[k]) for k in ("image", "texte") if a.get(k)}}
        out.append(_option(cid, e, "perso", False))
    return out


def _avec_fichier(cid: str, entrees: list[dict], propres: list[dict], couches: list[dict]) -> list[dict]:
    """Entrées venues d'un fichier : celles du pack embarqué remplacent (ou ajoutent) ; celles des couches du fichier ne font que compléter."""
    place = {o["valeur"]: i for i, o in enumerate(entrees)}
    for e in propres:
        o = _option(cid, e, "fichier", False)
        if e["valeur"] in place:
            entrees[place[e["valeur"]]] = o
        else:
            place[e["valeur"]] = len(entrees)
            entrees.append(o)
    for e in couches:
        if e["valeur"] not in place:
            place[e["valeur"]] = len(entrees)
            entrees.append(_option(cid, e, "fichier", False))
    return entrees


def fusionner(cid: str, base: dict, delta: dict, instantanes: tuple = ([], [])) -> list[dict]:
    """La liste complète : entrées du pack (avec surcharges), ajouts de l'utilisateur, entrées venues d'un fichier, le tout dans l'ordre demandé, puis le choix « Autre… » s'il y en a un."""
    entrees = _entrees_pack(cid, base, delta)
    entrees += _ajouts(cid, base, delta, {o["valeur"] for o in entrees})
    entrees = _avec_fichier(cid, entrees, *instantanes)
    masques = set(delta["masques"]) if base["droits"]["masquer"] else set()
    for o in entrees:
        o["masque"] = o["valeur"] in masques
    rang = {v: i for i, v in enumerate(delta["ordre"])}
    entrees.sort(key=lambda o: rang.get(o["valeur"], len(rang)))              # tri stable : ce qui n'est pas dans `ordre` garde sa place, à la suite
    if base["autre"]:
        entrees.append({"valeur": VALEUR_AUTRE, "libelle": base["autre"], "libre": True, "collection": cid, "origine": "pack", "modifie": False, "masque": False})
    return entrees


def lire_jeton(jeton: str) -> tuple[str, str | None]:
    """« $collections.<id> » (+ « #sans_autre » ou « #autre=<nom> » : réglage de l'élément) -> (identifiant, `autre`) ; `autre` : None = celui de la collection, "" = aucun, sinon son nom."""
    nom, _, option = jeton.partition(".")[2].partition("#")
    if option == "sans_autre":
        return nom, ""
    return nom, (option[len("autre="):] if option.startswith("autre=") else None)


def ecrire_jeton(cid: str, autre: str | None) -> str:
    """Le jeton d'une liste qui lit la collection `cid`, avec le choix « Autre… » réglé par l'élément (voir `lire_jeton`)."""
    return f"$collections.{cid}" + ("" if autre is None else "#sans_autre" if not autre else f"#autre={autre}")


def avec_autre(entrees: list[dict], autre: str | None) -> list[dict]:
    """La liste telle que l'élément la voit : son choix « Autre… » retiré (""), renommé (un nom) ou celui de la collection (None). Ne modifie pas `entrees`."""
    if autre is None:
        return entrees
    libres = [o for o in entrees if o.get("libre")]
    reste = [o for o in entrees if not o.get("libre")]
    if autre and libres:
        reste.append({**libres[0], "libelle": autre})
    elif autre:
        reste.append({"valeur": VALEUR_AUTRE, "libelle": autre, "libre": True, "origine": "pack", "modifie": False, "masque": False})
    return reste


def resoudre(pack, cid: str) -> dict | None:
    """La collection fusionnée : {id, nom, description, droits, autre, entrees} (None si le pack n'en a pas de ce nom). Gardée en mémoire jusqu'au prochain `oublier_collections`."""
    cache = pack._coll_cache
    if cid not in cache:
        base = pack.collections_def.get(cid)
        cache[cid] = None if base is None else {**{k: base[k] for k in ("id", "nom", "description", "droits", "autre")}, "entrees": fusionner(cid, base, lire_delta(pack, cid), lire_instantanes(pack, cid))}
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
