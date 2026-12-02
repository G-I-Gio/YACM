"""Ordre de dessin d'une carte (aucune dépendance à Qt).

L'ordre par défaut est celui de la pile du type (`graph.pile_of`), où chaque nœud « objets libres » est remplacé par les objets
de la carte qu'il dessine. Une carte peut porter sa propre liste `ordre` (jetons : identifiant d'instance, ou « obj:<id> » pour
un objet libre) : elle ne change QUE l'ordre de dessin. Le calcul des nœuds reste toujours dans l'ordre de la pile du type.
"""
from __future__ import annotations

from .graph import pile_of

OBJ = "obj:"


def _dessus_du_noeud(pack, t: dict, card: dict, iid: str, node) -> bool:
    inst = t["graphe"][iid]
    addr = f"{iid}.dessus"
    vals = card.get("valeurs") or {}
    if addr in vals:
        return bool(vals[addr])
    ent = inst.get("entrees") or {}
    if "dessus" in ent:
        return bool(ent["dessus"])
    return bool((node.entrees.get("dessus") or {}).get("defaut", False))


def default_sequence(pack, card: dict, t: dict) -> list[str]:
    """Ordre de dessin d'origine (du fond vers le dessus) : jetons des nœuds et des objets libres."""
    out: list[str] = []
    seen: set[str] = set()
    graphe = t.get("graphe", {})
    for iid in pile_of(t):
        node = pack.node_of(graphe[iid])
        if node is None:
            continue
        if node.id == "objets_libres":
            want = _dessus_du_noeud(pack, t, card, iid, node)
            toks = [OBJ + str(o["id"]) for o in card.get("objets", [])
                    if bool(o.get("dessus", o.get("kind") == "texte")) == want]
        else:
            toks = [iid]
        for k in toks:
            if k not in seen:
                seen.add(k)
                out.append(k)
    return out


def reconcile(base: list[str], ov: list[str]) -> list[str]:
    """Ordre enregistré mis en accord avec l'ordre d'origine : jetons disparus retirés, nouveaux jetons insérés
    juste après leur prédécesseur d'origine."""
    known = set(base)
    res: list[str] = []
    for k in ov or []:
        if k in known and k not in res:
            res.append(k)
    present = set(res)
    for i, k in enumerate(base):
        if k in present:
            continue
        j = i - 1
        while j >= 0 and base[j] not in present:
            j -= 1
        pos = res.index(base[j]) + 1 if j >= 0 else 0
        res.insert(pos, k)
        present.add(k)
    return res


def sequence(pack, card: dict, t: dict) -> tuple[list[str], bool]:
    """(ordre effectif, personnalisé ?) — personnalisé seulement si la carte porte un ordre différent de celui d'origine."""
    base = default_sequence(pack, card, t)
    ov = card.get("ordre")
    if not ov:
        return base, False
    seq = reconcile(base, ov)
    return seq, seq != base


def move(pack, card: dict, t: dict, token: str, d: int, listed, locked=()) -> bool:
    """Déplace `token` d'un cran parmi les calques `listed` (jetons visibles dans la liste) : d > 0 = vers le dessus.
    Un calque verrouillé (`locked`) ne bouge pas et garde sa place dans la liste : on saute par-dessus en échangeant avec le
    prochain calque libre. Enregistre `card["ordre"]` (supprimé s'il redevient l'ordre d'origine). Renvoie True si déplacé."""
    seq, _ = sequence(pack, card, t)
    ls = set(listed)
    slots = [i for i, k in enumerate(seq) if k in ls]
    vis = [seq[i] for i in slots]
    if token in set(locked) or token not in vis:
        return False
    i = vis.index(token)
    step = 1 if d > 0 else -1
    j = i + step
    while 0 <= j < len(vis) and vis[j] in set(locked):
        j += step
    if not 0 <= j < len(vis):
        return False
    vis[i], vis[j] = vis[j], vis[i]
    for s_, k in zip(slots, vis):
        seq[s_] = k
    set_order(pack, card, t, seq)
    return True


def set_order(pack, card: dict, t: dict, seq: list[str]) -> None:
    if seq == default_sequence(pack, card, t):
        card.pop("ordre", None)
    else:
        card["ordre"] = list(seq)


def normalize(pack, card: dict, t: dict) -> None:
    """Retire de `card["ordre"]` les jetons disparus (objet supprimé) ; l'ordre est supprimé s'il redevient celui d'origine."""
    if card.get("ordre"):
        set_order(pack, card, t, sequence(pack, card, t)[0])


def reset(card: dict) -> None:
    card.pop("ordre", None)


# --------------------------------------------------------------------------- ordre et verrous « d'origine » (style)
def node_tokens(seq: list[str]) -> list[str]:
    return [k for k in seq if not k.startswith(OBJ)]


def base_nodes(pack, card: dict, t: dict) -> list[str]:
    """Ordre d'origine du modèle, sans objets libres."""
    return node_tokens(default_sequence(pack, {**card, "objets": []}, t))


def current_nodes(pack, card: dict, t: dict) -> list[str]:
    return node_tokens(sequence(pack, card, t)[0])


def target_nodes(pack, card: dict, t: dict, style: dict | None) -> list[str]:
    """Ordre des calques du modèle voulu par le style (`ordre_calques`), sinon celui du modèle."""
    return reconcile(base_nodes(pack, card, t), (style or {}).get("ordre_calques") or [])


def set_nodes_order(pack, card: dict, t: dict, nodes: list[str]) -> None:
    """Impose l'ordre des calques du modèle ; les objets libres gardent leur place relative (ils suivent le calque qui les précédait)."""
    cur, _ = sequence(pack, card, t)
    after: dict = {None: []}
    anchor = None
    for k in cur:
        if k.startswith(OBJ):
            after.setdefault(anchor, []).append(k)
        else:
            anchor = k
    new = list(after.get(None, []))
    for k in nodes:
        new.append(k)
        new += after.get(k, [])
    set_order(pack, card, t, new)


def lock_state(card: dict, t: dict) -> dict[str, bool]:
    v = card.get("verrous") or {}
    return {k: bool(v.get(k, True)) for k in (t.get("graphe") or {})}


def target_locks(pack, type_id: str, t: dict, style: dict | None) -> dict[str, bool]:
    """Verrous d'origine : tous les calques verrouillés, sauf ce que le style déclare (`verrous`)."""
    from .uimodel import calques
    out = {k: True for k in calques(pack, type_id)}
    out.update({k: bool(v) for k, v in ((style or {}).get("verrous") or {}).items() if k in (t.get("graphe") or {})})
    return out


def apply_locks(card: dict, target: dict[str, bool]) -> None:
    card["verrous"] = dict(target)
