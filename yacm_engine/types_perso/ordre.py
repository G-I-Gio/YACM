"""Ordre des éléments d'un type : ordre d'affichage, dépendances, éléments auxiliaires."""
from __future__ import annotations


from .modification import modifier_type


def depend_de(g: dict, a: str, b: set[str]) -> bool:
    """L'élément `a` lit-il, directement ou de proche en proche (liens), l'un des éléments de `b` ?"""
    vus, pile = set(), [a]
    while pile:
        x = pile.pop()
        if x in vus or x not in g:
            continue
        vus.add(x)
        for v in ((g[x].get("entrees") or {}).values()):
            lien = v.get("lien") if isinstance(v, dict) else None
            if lien:
                if lien[0] in b:
                    return True
                pile.append(lien[0])
    return False


def placer_avant(g: dict, pile: list[str], racine: str, avant: str) -> list[str]:
    """Pile où `racine` et ce qu'il lit (de proche en proche) passent juste avant `avant` s'ils étaient après : un lien ne vise que des éléments évalués plus tôt."""
    besoin, a_voir = set(), [racine]
    while a_voir:
        x = a_voir.pop()
        if x in besoin or x not in g:
            continue
        besoin.add(x)
        for v in (g[x].get("entrees") or {}).values():
            lien = v.get("lien") if isinstance(v, dict) else None
            if lien:
                a_voir.append(lien[0])
    i = pile.index(avant)
    bouge = [x for x in pile[i + 1:] if x in besoin]
    reste = [x for x in pile if x not in bouge]
    j = reste.index(avant)
    return reste[:j] + bouge + reste[j:]


def elements_ordonnes(pack, type_id: str) -> list[str]:
    """Identifiants des éléments visibles dans la liste « Éléments du type », dans l'ordre d'AFFICHAGE des onglets Contenu et Style (`ui.ordre`).
    Ni les éléments de service ni les nœuds d'objets libres n'y sont."""
    from ..uimodel import instances
    g = pack.types[type_id]["graphe"]
    aux = auxiliaires(g)
    ui = instances(pack, type_id, tout=True)
    rang = {i["id"]: (i["ordre"], n) for n, i in enumerate(ui)}
    visibles = [i["id"] for i in ui if i["id"] not in aux and i["noeud"] != "objets_libres"]
    # un élément qui a des éléments de service s'affiche là où s'affiche le premier d'entre eux (la liste déroulante d'un texte prédéfini, par exemple)
    return sorted(visibles, key=lambda x: min([rang[x], *(rang[a] for a in auxiliaires_de(g, x))]))


def deplacer_element(pack, type_id: str, iid: str, sens: int) -> bool:
    """Monte (`sens` < 0) ou descend (`sens` > 0) un élément d'un cran dans l'ordre d'AFFICHAGE des onglets Contenu et Style. L'ordre de dessin sur la carte
    et l'ordre de calcul ne changent pas (l'ordre de dessin se règle dans l'onglet Calques). Renvoie faux s'il est déjà au bout.
    Une version de sécurité est faite d'abord."""
    with modifier_type(pack, type_id, f"avant déplacement {iid}") as m:
        if iid not in m.g:
            raise ValueError(f"élément inconnu : {iid}")
        ordre = elements_ordonnes(pack, type_id)
        if iid not in ordre:
            raise ValueError("cet élément de service se déplace avec son élément")
        i = ordre.index(iid)
        j = i + (1 if sens > 0 else -1)
        if j < 0 or j >= len(ordre):
            m.annuler()
            return False
        ordre[i], ordre[j] = ordre[j], ordre[i]
        for n, x in enumerate(ordre, 1):
            m.g[x].setdefault("ui", {})["ordre"] = n * 10
            for a in auxiliaires_de(m.g, x):                      # les éléments de service suivent (juste avant, comme à la création)
                m.g[a].setdefault("ui", {})["ordre"] = n * 10 - 1
    return True


def auxiliaires(graphe: dict) -> set[str]:
    """Éléments « de service » : ceux qu'un autre élément du même nom lit (le choix d'un texte prédéfini…). On ne les montre ni ne les retire seuls."""
    out = set()
    for iid, inst in graphe.items():
        for v in ((inst.get("entrees") or {}).values() if isinstance(inst, dict) else []):
            lien = v.get("lien") if isinstance(v, dict) else None
            if lien and lien[0] != iid and lien[0].startswith(iid + "_") and lien[0] in graphe:
                out.add(lien[0])
    return out


def auxiliaires_de(g: dict, iid: str) -> set[str]:
    """Les éléments de service de `iid` : ceux que `iid` lit et qui portent son nom (`<iid>_sel`, `<iid>_tab`…)."""
    liens = {(v.get("lien") or [None])[0] for v in ((g[iid].get("entrees") or {}).values()) if isinstance(v, dict)}
    return {a for a in auxiliaires(g) if a.startswith(iid + "_") and a in liens}
