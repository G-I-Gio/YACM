"""Styles, nouvelles cartes et conversions (aucune dépendance à Qt). Voir SPEC_V4_WORKFLOW.md, sections 6 et 13.3.

Un style (PACKS/<id>/styles/*.json) : {"id", "nom", "groupe", "ordre", "type", "valeurs": {"instance.entrée": valeur}, "etats": {clé: état}}.
Les valeurs « gérées » d'une carte (celles qu'un style fixe) sont rangées en catégories :
fond · couleurs · polices · tailles · placement · textes. Les autres valeurs (contenu) ne sont jamais touchées par un style,
sauf par « tout réinitialiser » et par la conversion de type.
"""
from __future__ import annotations

import os
import copy
from pathlib import Path

from . import ordre as _ordre
from .uimodel import element_keys, instances

CATEGORIES = [("fond", "Fond et décors"), ("couleurs", "Couleurs et dégradés"), ("polices", "Polices"),
              ("tailles", "Tailles de texte"), ("placement", "Placement des éléments"),
              ("textes", "Textes du haut / du bas par défaut")]
BY_WIDGET = {"peinture": "couleurs", "contour": "couleurs", "police": "polices", "taille_auto": "tailles", "bordure": "couleurs"}


# --------------------------------------------------------------------------- portées : pack · type · variante
def scope_of(st: dict) -> str:
    """« variante » : style propre à une variante (champ `variante_de`) · « type » : propre à un type (`type`) · « pack » : à tout le pack.
    Une variante elle-même (`variante: true`) est un style de type, choisi comme point de départ d'une carte."""
    if st.get("variante_de"):
        return "variante"
    return "type" if st.get("type") else "pack"


def is_variant(st: dict) -> bool:
    return bool(st.get("variante")) and bool(st.get("type"))


def type_of_style(pack, st: dict) -> str | None:
    if st.get("variante_de"):
        return (pack.styles.get(st["variante_de"]) or {}).get("type")
    return st.get("type")


def variants_of(pack, type_id: str) -> list[str]:
    return [sid for sid, st in pack.styles.items() if is_variant(st) and st["type"] == type_id]


def card_variant(pack, card: dict) -> str | None:
    """Variante de la carte : celle qu'elle a reçue à la création ou lors du dernier changement de variante."""
    v = card.get("variante")
    if v in pack.styles:
        return v
    sid = (card.get("style_origine") or {}).get("id")
    st = pack.styles.get(sid) or {}
    return sid if is_variant(st) and st["type"] == card.get("type") else None


def usable_styles(pack, card: dict) -> list[str]:
    """Styles applicables à la carte, sans changer de type : ceux du pack, ceux de son type (variantes comprises), ceux de sa variante."""
    cur, var = card.get("type"), card_variant(pack, card)
    out = []
    for sid, st in pack.styles.items():
        sc = scope_of(st)
        if sc == "pack" or (sc == "type" and st["type"] == cur) or (sc == "variante" and st["variante_de"] == var):
            out.append(sid)
    return out


def _resolve(pack, v):
    return pack.token(v) if isinstance(v, str) and v.startswith("$") else copy.deepcopy(v)


def _exposees_par_element(iid: str, inst: dict, node, out: dict) -> None:
    """Entrées qu'un élément (recette) rend déplaçables (« calque ») ou réglables en style alors que son nœud ne les expose pas."""
    for name, ex in (inst.get("expose") or {}).items():
        if name not in node.entrees or f"{iid}.{name}" in out:
            continue
        spec = node.entrees[name]
        if ex == "calque":
            out[f"{iid}.{name}"] = "placement"
        elif ex == "style":                                          # réglage de style donné par la recette : enregistré avec la variante
            out[f"{iid}.{name}"] = spec.get("categorie") or BY_WIDGET.get(spec.get("widget"), "fond")


def managed_map(pack, type_id: str) -> dict[str, str]:
    """{adresse: catégorie} des valeurs de style du type (contenu exclu, sauf `valeurs_style` de l'instance)."""
    t = pack.types[type_id]
    out: dict[str, str] = {}
    for iid, inst in t["graphe"].items():
        node = pack.node_of(inst)
        if node is None:
            continue
        for name, spec in node.entrees.items():
            addr = f"{iid}.{name}"
            cat = spec.get("categorie")
            if cat is None:
                if spec.get("expose") == "calque":
                    cat = "placement"
                elif spec.get("expose") == "style":
                    cat = BY_WIDGET.get(spec.get("widget"), "fond")
            if cat:
                out[addr] = cat
        _exposees_par_element(iid, inst, node, out)
        for name in inst.get("valeurs_style") or []:
            out[f"{iid}.{name}"] = "textes"
        if node.etat_defaut() == "option" or inst.get("etat") == "option":
            out[f"{iid}.actif"] = "fond"
    return out


def resolve_etats(pack, type_id: str, style: dict | None) -> dict[str, str]:
    out = {k: sp["defaut"] for k, sp in element_keys(pack, type_id).items()}
    out.update((style or {}).get("etats") or {})
    return out


def resolve_style(pack, style_id: str, type_id: str | None = None) -> dict:
    """Valeurs gérées d'un style, à plat : {adresse: valeur} (valeurs du style, limitées à celles que le type gère)."""
    st = pack.styles.get(style_id, {})
    type_id = type_id or type_of_style(pack, st)
    mm = managed_map(pack, type_id)
    return {a: copy.deepcopy(v) for a, v in (st.get("valeurs") or {}).items() if a in mm}


def managed_of(pack, card: dict) -> dict:
    """Valeurs gérées actuelles de la carte (celles qui existent), à plat."""
    mm = managed_map(pack, card["type"])
    snap = (card.get("style_origine") or {}).get("snapshot") or {}
    vals = card.get("valeurs") or {}
    return {a: vals[a] for a in vals if a in mm or a in snap}


def content_defaults(pack, type_id: str) -> dict:
    """Valeurs initiales des champs de contenu exposés (graphe > défaut du nœud)."""
    out = {}
    for ui in instances(pack, type_id):
        inst = pack.types[type_id]["graphe"][ui["id"]]
        for ch in ui["champs"]:
            if ch.get("widget") in ("choix", "nombre") and ch.get("lie") and (ch.get("options") or ch.get("liste_cles")) and ch["cle"] in ui["node"].entrees \
                    and ui["node"].entrees[ch["cle"]].get("widget") in ("ligne", "multiligne"):
                out[ch["lie"]] = (ch.get("liste_cles") or [o["valeur"] for o in ch["options"]])[0]      # sélecteur d'une table : la première clé, jamais une valeur absente de la table
                continue
            name = ch["cle"]
            if name not in ui["node"].entrees:               # case d'activation placée dans Contenu : son état n'est pas un contenu
                continue
            if "entrees" in inst and name in inst["entrees"]:
                out[ch["lie"]] = _resolve(pack, inst["entrees"][name])
            else:
                d = ui["node"].entrees[name].get("defaut")
                out[ch["lie"]] = _resolve(pack, d)
    return out


def new_card(pack, style_id: str | None = None) -> dict:
    if style_id not in pack.styles:
        style_id = next((i for i, x in pack.styles.items() if is_variant(x)), None) or next(iter(pack.styles), None)
    st = pack.styles.get(style_id, {})
    type_id = type_of_style(pack, st) or next(iter(pack.types), None)
    m = resolve_style(pack, style_id, type_id)
    vals = content_defaults(pack, type_id)
    vals.update(copy.deepcopy(m))
    from .uimodel import calques
    card = {"format": 4, "pack": pack.id, "type": type_id,
            "style_origine": {"id": style_id, "nom": st.get("nom", style_id), "snapshot": copy.deepcopy(m)},
            "valeurs": vals, "etats": resolve_etats(pack, type_id, st), "objets": [],
            "verrous": {k: True for k in calques(pack, type_id)}}
    t_ = pack.types[type_id]
    card["verrous"] = _ordre.target_locks(pack, type_id, t_, st)
    card["objets"] = [{**copy.deepcopy(o), "id": o.get("id") or f"o{k}"} for k, o in enumerate(st.get("objets") or [], 1)]      # objets libres fournis par le style (ex. illustration d'un dos)
    if st.get("ordre_calques"):
        _ordre.set_nodes_order(pack, card, t_, _ordre.target_nodes(pack, card, t_, st))
    var = style_id if is_variant(st) else (st.get("variante_de") if scope_of(st) == "variante" else None)
    if var:
        card["variante"] = var
    return card


# --------------------------------------------------------------------------- différences et application
def style_diff(pack, card: dict) -> dict[str, list[str]]:
    """Pour chaque catégorie : adresses que l'utilisateur a modifiées par rapport au style d'origine (instantané)."""
    snap = (card.get("style_origine") or {}).get("snapshot") or {}
    cur = managed_of(pack, card)
    mm = managed_map(pack, card["type"])
    out: dict[str, list] = {c: [] for c, _ in CATEGORIES}
    for a, v in cur.items():
        if a in snap and snap[a] != v:
            out[mm.get(a, "textes")].append(a)
    out["placement"] += placement_diff(pack, card)
    return out


def _origin_style(pack, card: dict) -> dict | None:
    return pack.styles.get((card.get("style_origine") or {}).get("id"))


def placement_diff(pack, card: dict) -> list[str]:
    """« @ordre » / « @verrous » si l'ordre des calques ou leurs verrous diffèrent de ceux du style d'origine (ou du modèle)."""
    t = pack.types[card["type"]]
    st = _origin_style(pack, card)
    out = []
    if _ordre.current_nodes(pack, card, t) != _ordre.target_nodes(pack, card, t, st):
        out.append("@ordre")
    tl = _ordre.target_locks(pack, card["type"], t, st)
    if any(_ordre.lock_state(card, t).get(k, True) != tl.get(k, True) for k in t.get("graphe") or {}):
        out.append("@verrous")
    return out


def style_changes(pack, card: dict, style_id: str) -> dict[str, int]:
    """Nombre d'éléments qui changeraient si on appliquait le style tel quel (information pour la boîte de dialogue)."""
    new = resolve_style(pack, style_id, card.get("type"))
    cur = managed_of(pack, card)
    mm = managed_map(pack, card["type"])
    out = {c: 0 for c, _ in CATEGORIES}
    for a in set(new) | set(cur):
        if new.get(a) != cur.get(a):
            out[mm.get(a, "textes")] += 1
    return out


def apply_style(pack, card: dict, style_id: str, cats: set[str], reset: bool, keep_objects: bool = True) -> dict:
    """COPIE les réglages du style dans la carte. reset=False : les éléments modifiés sont conservés ; reset=True : tout est
    réinitialisé, textes et données compris. Les objets libres ne sont retirés que par reset=True avec keep_objects=False.
    La catégorie « placement » remet aussi l'ordre des calques du modèle et leurs verrous à ceux du style (même sans reset)."""
    st = pack.styles[style_id]
    t_ = pack.types[card["type"]]
    if "placement" in cats:
        _ordre.set_nodes_order(pack, card, t_, _ordre.target_nodes(pack, card, t_, st))      # cocher Placement = remettre l'ordre
        _ordre.apply_locks(card, _ordre.target_locks(pack, card["type"], t_, st))            # et les verrous du style (jamais protégés)
    new = resolve_style(pack, style_id, card["type"])
    snap_tree = (card.get("style_origine") or {}).get("snapshot") or {}
    cur = managed_of(pack, card)
    mm = managed_map(pack, card["type"])
    vals = card["valeurs"]
    new_snap = copy.deepcopy(snap_tree)
    for a in set(new) | set(cur) | set(snap_tree):
        if mm.get(a, "textes") not in cats:
            continue
        modified = a in cur and a in snap_tree and cur[a] != snap_tree[a]
        if a in new:
            new_snap[a] = copy.deepcopy(new[a])
        else:
            new_snap.pop(a, None)
        if modified and not reset:
            continue
        if a in new:
            vals[a] = copy.deepcopy(new[a])
        else:
            vals.pop(a, None)
    if scope_of(st) != "pack" or st.get("etats") is not None:       # un style de pack sans états laisse ceux de la carte
        card["etats"] = resolve_etats(pack, card["type"], st)
    if reset:
        card.pop("marge", None)                                   # réinitialiser = retrouver la marge du style
    if is_variant(st):
        card["variante"] = style_id
    card["style_origine"] = {"id": style_id, "nom": st.get("nom", style_id), "snapshot": new_snap}
    if reset:                                   # textes et données repartent aussi du style (objets libres conservés sauf demande)
        if not keep_objects:
            card["objets"] = []
            card.pop("ordre", None)
        fresh = new_card(pack, style_id)
        for a, v in fresh["valeurs"].items():
            if a not in mm:
                vals[a] = v
    return card


def convert_card(pack, card: dict, style_id: str, cats: set[str] | None = None, reset: bool = False, keep_objects: bool = True) -> dict:
    """Change le type de la carte (en place) : repart d'une carte neuve du style choisi et reporte les contenus qui existent
    dans le nouveau type (même adresse, même nœud). Catégorie décochée = on garde les réglages de la carte pour les éléments
    qui existent dans le nouveau type ; cochée = ceux du style, sauf vos éléments modifiés si reset=False."""
    cats = {c for c, _ in CATEGORIES} if cats is None else cats
    old = copy.deepcopy(card)
    diffs = style_diff(pack, old)
    new = new_card(pack, style_id)
    old_mm, new_mm = managed_map(pack, old["type"]), managed_map(pack, new["type"])
    old_g, new_g = pack.types[old["type"]]["graphe"], pack.types[new["type"]]["graphe"]

    def same_node(addr):
        iid = addr.split(".")[0]
        return iid in old_g and iid in new_g and old_g[iid]["noeud"] == new_g[iid]["noeud"]

    keep = set()
    for cid, _ in CATEGORIES:
        if cid == "textes":
            continue
        if cid not in cats:
            keep.update(a for a in managed_of(pack, old) if old_mm.get(a) == cid)
        elif not reset:
            keep.update(diffs.get(cid, []))
    for a in keep:
        if a in old["valeurs"] and a in new["valeurs"] and a in new_mm and same_node(a):
            new["valeurs"][a] = old["valeurs"][a]
    new["objets"] = old.get("objets", []) if (keep_objects or not reset) else []
    if not reset:                      # « tout réinitialiser » repart aussi des textes et données du nouveau style
        for a, v in old["valeurs"].items():
            if a in new["valeurs"] and a not in new_mm and same_node(a) and v not in (None, ""):
                new["valeurs"][a] = v
        for a in diffs.get("textes", []):
            if a in new["valeurs"] and a in old["valeurs"] and same_node(a):
                new["valeurs"][a] = old["valeurs"][a]
    keep_o = keep_v = "placement" not in cats
    if keep_o and old.get("ordre"):
        new["ordre"] = old["ordre"]
    if keep_v:
        nt = new_g
        new["verrous"] = {**new.get("verrous", {}), **{k: v for k, v in (old.get("verrous") or {}).items()
                                                      if k in nt and k in old_g and old_g[k]["noeud"] == nt[k]["noeud"]}}
    card.clear()
    card.update(new)
    return card


def save_style(pack, card: dict, nom: str, slug: str, groupe: str = "Mes styles", portee: str = "type") -> dict:
    """Style construit depuis la carte (valeurs gérées + états) ; l'écriture du fichier est faite par l'appelant.
    portee : « pack » (utilisable par tous les types ; sans états), « type » (ce type) ou « variante » (la variante de la carte)."""
    mm = managed_map(pack, card["type"])
    vals = {a: copy.deepcopy(v) for a, v in (card.get("valeurs") or {}).items() if a in mm}
    out = {"id": slug, "nom": nom, "groupe": groupe, "ordre": 500, "valeurs": vals}
    var = card_variant(pack, card)
    if portee == "variante" and var:
        out["variante_de"] = var
    elif portee != "pack":
        out["type"] = card["type"]
    if portee != "pack":
        out["etats"] = copy.deepcopy(card.get("etats") or {})
    t = pack.types[card["type"]]
    nodes = _ordre.current_nodes(pack, card, t)
    if nodes != _ordre.base_nodes(pack, card, t):
        out["ordre_calques"] = nodes
    from .graph import _marge_valide
    if _marge_valide(card.get("marge")):                   # marge propre à la carte : elle devient celle du style
        out["marge"] = _marge_valide(card["marge"])
    libres = {k: False for k, v in _ordre.lock_state(card, t).items() if not v}
    if libres:
        out["verrous"] = libres
    return out


def write_user_style(pack, obj: dict) -> Path:
    import json
    d = pack.user / "styles"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{obj['id']}.json"
    tmp = f.with_suffix(".json.tmp")                       # écriture atomique : jamais de fichier de style à moitié écrit
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, f)
    return f
