"""Éléments liés d'un type personnel : quels éléments se déplacent ensemble (voir `yacm_engine/liaisons.py`). Une version de sécurité est faite d'abord ; une erreur n'écrit rien."""
from __future__ import annotations

from .. import liaisons as _liaisons
from .modification import modifier_type


def _appartenance(g: dict) -> dict:
    return {iid: inst["liaison"] for iid, inst in g.items() if inst.get("liaison")}


def nettoyer_liaisons(typ: dict, garder=()) -> None:
    """Dissout les liaisons qui n'ont plus qu'un membre (sauf celles de `garder`, qui attendent leur 2e membre) et retire les réglages des liaisons disparues."""
    g = typ.get("graphe") or {}
    for orpheline in _liaisons.liens_orphelins(_appartenance(g)) - set(garder):
        for inst in g.values():
            if inst.get("liaison") == orpheline:
                inst.pop("liaison")
    vivantes = set(_appartenance(g).values()) | set(garder)
    reste = {k: v for k, v in (typ.get("liaisons") or {}).items() if k in vivantes}
    if reste:
        typ["liaisons"] = reste
    else:
        typ.pop("liaisons", None)


def regler_liaison(pack, type_id: str, iid: str, liaison: str | None, nom: str | None = None) -> str | None:
    """Met l'élément `iid` dans la liaison `liaison` (identifiant existant), dans une nouvelle (`liaison="nouveau"`, de nom `nom`) ou hors de toute liaison (`None`).
    Renvoie l'identifiant de la liaison obtenue (None si l'élément n'est plus lié). Une liaison qui n'a plus qu'un membre se dissout, sauf celle qu'on vient de créer."""
    with modifier_type(pack, type_id, f"avant liaison {iid}") as m:
        if iid not in m.g:
            raise ValueError(f"élément inconnu : {iid}")
        liaisons = m.typ.setdefault("liaisons", {})
        if liaison == "nouveau":
            liaison = _liaisons.nouvel_id(liaisons)
            liaisons[liaison] = {"nom": (nom or "").strip() or liaison, "rotation": False}
        elif liaison is not None and liaison not in liaisons:
            raise ValueError(f"liaison inconnue : {liaison}")
        if liaison is None:
            m.g[iid].pop("liaison", None)
        else:
            m.g[iid]["liaison"] = liaison
        nettoyer_liaisons(m.typ, garder=(liaison,) if liaison else ())
        return m.g[iid].get("liaison")


def regler_options_liaison(pack, type_id: str, liaison: str, rotation: bool | None = None, nom: str | None = None) -> None:
    """Réglages d'une liaison : `rotation` (rotation synchronisée) et `nom`."""
    with modifier_type(pack, type_id, f"avant réglage de la liaison {liaison}") as m:
        if liaison not in (m.typ.get("liaisons") or {}):
            raise ValueError(f"liaison inconnue : {liaison}")
        r = m.typ["liaisons"][liaison]
        if rotation is not None:
            r["rotation"] = bool(rotation)
        if nom is not None:
            if not nom.strip():
                raise ValueError("le nom est obligatoire")
            r["nom"] = nom.strip()
