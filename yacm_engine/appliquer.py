"""Appliquer des réglages d'une carte à d'autres cartes, d'après les champs identiques (aucune dépendance à Qt).

Un champ est « identique » quand il a la même adresse « instance.entrée » sur le même type de nœud : deux types qui héritent d'une même base partagent par exemple `titre.peinture`. Les réglages sont désignés par des clés :

    valeurs:<instance.entrée>   une valeur (apparence ou contenu)        etats:<clé>   un élément oui / option / non
    ordre                       ordre de dessin des calques du modèle    verrous       verrous des calques communs
    objet:<id>                  un objet libre de la carte source (copié, lié par `lien` aux copies déjà faites)
"""
from __future__ import annotations

import copy
import uuid

from . import ordre as _ordre
from . import styles as sty
from .uimodel import element_keys

ABSENT = "\0absent"

GROUPES = [("apparence", "Apparence"), ("textes", "Textes et contenus"), ("etats", "Éléments activés / désactivés"),
           ("calques", "Ordre et verrous des calques"), ("objets", "Objets ajoutés à la carte")]
SORTIES_APPARENCE = {"fond", "couleurs", "polices", "tailles", "placement"}


def _graphe(pack, card):
    return (pack.types.get(card.get("type")) or {}).get("graphe") or {}


def same_node(pack, a: dict, b: dict, iid: str) -> bool:
    ga, gb = _graphe(pack, a), _graphe(pack, b)
    return iid in ga and iid in gb and ga[iid]["noeud"] == gb[iid]["noeud"]


def _entree_ok(pack, target: dict, iid: str, name: str) -> bool:
    node = pack.node_of(_graphe(pack, target)[iid])
    return node is not None and (name in node.entrees or name.split(".")[-1] == "actif")


def has_objets_node(pack, card: dict) -> bool:
    return any((pack.node_of(i) is not None and pack.nodes[i["noeud"]].id == "objets_libres") for i in _graphe(pack, card).values())


# --------------------------------------------------------------------------- candidats (côté carte source)
def _get(card: dict, key: str):
    kind, _, name = key.partition(":")
    if kind == "valeurs":
        return (card.get("valeurs") or {}).get(name, ABSENT)
    if kind == "etats":
        return (card.get("etats") or {}).get(name, ABSENT)
    return None


def candidates(pack, source: dict, baseline: dict | None, own_vars: set[str] = frozenset()) -> list[dict]:
    """Réglages de la carte source : [{key, groupe, label, modifie}] ; `modifie` = diffère de `baseline` (dernier état enregistré)."""
    base = baseline or {}
    mm = sty.managed_map(pack, source["type"])
    out = []
    vals, bvals = source.get("valeurs") or {}, base.get("valeurs") or {}
    for a in sorted(set(vals) | set(bvals)):
        if a in own_vars or a not in vals:
            continue
        iid = a.split(".")[0]
        if iid not in _graphe(pack, source):
            continue
        cat = mm.get(a, "textes")
        out.append({"key": f"valeurs:{a}", "groupe": "apparence" if cat in SORTIES_APPARENCE else "textes", "cat": cat,
                    "modifie": bvals.get(a, ABSENT) != vals[a] and bool(base)})
    for k in sorted(element_keys(pack, source["type"])):
        cur = (source.get("etats") or {}).get(k, ABSENT)
        out.append({"key": f"etats:{k}", "groupe": "etats", "modifie": bool(base) and (base.get("etats") or {}).get(k, ABSENT) != cur and cur != ABSENT})
    t = pack.types[source["type"]]
    if base.get("type") == source["type"]:
        ordre_modifie = _ordre.current_nodes(pack, source, t) != _ordre.current_nodes(pack, base, t)
    else:
        ordre_modifie = bool(base) and bool(source.get("ordre"))
    out.append({"key": "ordre", "groupe": "calques", "modifie": ordre_modifie})
    out.append({"key": "verrous", "groupe": "calques",
                "modifie": bool(base) and base.get("type") == source["type"] and _ordre.lock_state(source, t) != _ordre.lock_state(base, t)})
    bobj = {o.get("id"): o for o in base.get("objets") or []}
    for o in source.get("objets") or []:
        out.append({"key": f"objet:{o['id']}", "groupe": "objets", "modifie": bobj.get(o["id"]) != o})
    return out


# --------------------------------------------------------------------------- côté carte cible
def applicable(pack, source: dict, target: dict, key: str) -> bool:
    kind, _, name = key.partition(":")
    if kind == "valeurs":
        iid, _, sub = name.partition(".")
        return same_node(pack, source, target, iid) and _entree_ok(pack, target, iid, sub)
    if kind == "etats":
        iid = name.split(".")[0]
        return same_node(pack, source, target, iid) and name in element_keys(pack, target["type"])
    if key == "ordre":
        return source.get("type") == target.get("type")
    if key == "verrous":
        return any(same_node(pack, source, target, i) for i in _graphe(pack, source))
    if kind == "objet":
        return has_objets_node(pack, target)
    return False


def ensure_liens(source: dict, keys: list[str]) -> None:
    """Donne un lien stable aux objets copiés : une nouvelle application met à jour les copies au lieu de les dupliquer."""
    for k in keys:
        if k.startswith("objet:"):
            o = next((x for x in source.get("objets") or [] if x["id"] == k[6:]), None)
            if o is not None and not o.get("lien"):
                o["lien"] = uuid.uuid4().hex[:10]


def _next_id(card: dict) -> str:
    used = {o.get("id") for o in card.get("objets", [])}
    n = 1
    while f"o{n}" in used:
        n += 1
    return f"o{n}"


def effective(pack, source: dict, target: dict, key: str) -> bool:
    """La clé changerait-elle quelque chose sur cette carte ?"""
    if not applicable(pack, source, target, key):
        return False
    kind, _, name = key.partition(":")
    if kind in ("valeurs", "etats"):
        return _get(source, key) != _get(target, key)
    if key == "ordre":
        t = pack.types[target["type"]]
        return _ordre.current_nodes(pack, source, pack.types[source["type"]]) != _ordre.current_nodes(pack, target, t)
    if key == "verrous":
        sg = _graphe(pack, source)
        ls, lt = _ordre.lock_state(source, pack.types[source["type"]]), _ordre.lock_state(target, pack.types[target["type"]])
        return any(ls[i] != lt.get(i, True) for i in sg if same_node(pack, source, target, i))
    if kind == "objet":
        o = next((x for x in source.get("objets") or [] if x["id"] == name), None)
        if o is None:
            return False
        twin = next((x for x in target.get("objets") or [] if o.get("lien") and x.get("lien") == o["lien"]), None)
        return twin is None or {k: v for k, v in twin.items() if k != "id"} != {k: v for k, v in o.items() if k != "id"}
    return False


def series_key(key: str) -> str:
    """Clé telle que la série la connaît (`ecarts`) : les objets forment un seul réglage « objets »."""
    return "objets" if key.startswith("objet:") else key


def apply_keys(pack, source: dict, target: dict, keys: list[str], replace_objects: bool = False) -> list[str]:
    """Écrit les réglages dans `target` (en place). Renvoie les clés effectivement appliquées."""
    done = []
    st, tt = pack.types[source["type"]], pack.types[target["type"]]
    objet_keys = [k for k in keys if k.startswith("objet:") and applicable(pack, source, target, k)]
    if replace_objects and objet_keys:
        target["objets"] = []
        target.pop("ordre", None)
    for k in keys:
        if not applicable(pack, source, target, k):
            continue
        kind, _, name = k.partition(":")
        if kind in ("valeurs", "etats"):
            d = target.setdefault(kind, {})
            v = _get(source, k)
            if v == ABSENT:
                if name in d:
                    d.pop(name)
                    done.append(k)
            elif d.get(name, ABSENT) != v:
                d[name] = copy.deepcopy(v)
                done.append(k)
        elif k == "ordre":
            _ordre.set_nodes_order(pack, target, tt, _ordre.current_nodes(pack, source, st))
            done.append(k)
        elif k == "verrous":
            lk = target.setdefault("verrous", {})
            ls = _ordre.lock_state(source, st)
            for i in _graphe(pack, source):
                if same_node(pack, source, target, i):
                    lk[i] = ls[i]
            done.append(k)
        elif kind == "objet":
            o = next((x for x in source.get("objets") or [] if x["id"] == name), None)
            if o is None:
                continue
            copie = copy.deepcopy(o)
            twin = next((x for x in target.setdefault("objets", []) if o.get("lien") and x.get("lien") == o["lien"]), None)
            if twin is not None:
                copie["id"] = twin["id"]
                target["objets"][target["objets"].index(twin)] = copie
            else:
                copie["id"] = _next_id(target)
                copie["verrou"] = False
                target["objets"].append(copie)
                _place_like(pack, source, target, o, copie)
            done.append(k)
    return done


def _place_like(pack, source: dict, target: dict, o: dict, copie: dict) -> None:
    """Un objet copié se place dans l'ordre de dessin comme dans la carte source (après le même calque), si la source a un ordre propre."""
    if not source.get("ordre") or source.get("type") != target.get("type"):
        return
    st = pack.types[source["type"]]
    seq, _ = _ordre.sequence(pack, source, st)
    tok = _ordre.OBJ + o["id"]
    if tok not in seq:
        return
    i = seq.index(tok)
    anchor = next((k for k in reversed(seq[:i]) if not k.startswith(_ordre.OBJ)), None)
    tseq, _ = _ordre.sequence(pack, target, st)
    new = _ordre.OBJ + copie["id"]
    if new in tseq:
        tseq.remove(new)
    at = tseq.index(anchor) + 1 if anchor in tseq else 0
    tseq.insert(at, new)
    _ordre.set_order(pack, target, st, tseq)
