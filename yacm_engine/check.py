"""Contrôleur de pack : repère les erreurs de description avant le rendu (nœud inconnu, entrée inconnue, lien cassé, style qui vise une entrée absente…).

`check_pack` ne fait qu'enchaîner de petites règles, chacune dans sa fonction (`_manifeste`, `_noeuds`, `_type`, `_style`…) ; chaque règle renvoie une liste de messages."""
from __future__ import annotations

from . import bibliotheque_profils, droits_palettes, section_export
from .graph import pile_of
from .nodes import TYPES

ETATS = ("oui", "option", "non")


def check_pack(pack) -> list[str]:
    """Liste de messages d'erreur (vide = pack correct). Reprend aussi les erreurs de chargement."""
    out = list(pack.errors)
    out += _manifeste(pack.manifest)
    out += droits_palettes.erreurs(pack.manifest)
    out += section_export.erreurs(pack.manifest)
    out += bibliotheque_profils.erreurs(pack)
    out += _noeuds(pack)
    gens = pack.manifest.get("generateurs") or {}
    out += _generateurs(gens)
    for tid, t in pack.types.items():
        out += _type(pack, tid, t, gens)
    for sid, st in pack.styles.items():
        out += _style(pack, sid, st)
    for tid in pack.types:
        if not any(st.get("variante") and st.get("type") == tid for st in pack.styles.values()):
            out.append(f"Type {tid} : aucune variante (impossible de créer une carte de ce type)")
    return out


# --------------------------------------------------------------------------- pack, nœuds, générateurs
def _manifeste(m: dict) -> list[str]:
    out = [f"pack.json : « {key} » manquant" for key in ("id", "nom", "version", "format") if key not in m]
    fmt = m.get("format")
    if not (isinstance(fmt, list) and len(fmt) == 2 and all(isinstance(x, int) and x > 0 for x in fmt)):
        out.append(f"pack.json : « format » doit être [largeur, hauteur] (reçu {fmt!r})")
    return out


def _noeuds(pack) -> list[str]:
    return [f"Nœud {nid}.{name} : type inconnu {spec.get('type')!r}"
            for nid, node in pack.nodes.items() for name, spec in node.entrees.items() if spec.get("type") not in TYPES]


def _generateurs(gens: dict) -> list[str]:
    from . import series as _ser
    out = []
    for gid, g in gens.items():
        try:
            _ser.generator_values(g)
        except (_ser.SerieError, ValueError, TypeError) as exc:          # type inconnu, bornes absurdes, nombre mal écrit
            out.append(f"pack.json : générateur {gid} invalide ({exc})")
    return out


# --------------------------------------------------------------------------- types
def _type(pack, tid: str, t: dict, gens: dict) -> list[str]:
    out = _serie(tid, t, gens)
    if not t.get("nom"):
        out.append(f"Type {tid} : « nom » obligatoire")
    graphe = t.get("graphe")
    if not isinstance(graphe, dict) or not graphe:
        return out + [f"Type {tid} : « graphe » absent ou vide"]
    out += [f"Type {tid} : « pile » cite l'instance inconnue {iid!r}" for iid in t.get("pile") or [] if iid not in graphe]
    pile = pile_of(t)
    for iid, inst in graphe.items():
        out += _instance(pack, f"Type {tid}, instance {iid}", iid, inst, graphe, pile)
    return out


def _serie(tid: str, t: dict, gens: dict) -> list[str]:
    sd = t.get("serie")
    if sd is None:
        return []
    out = []
    vs = sd.get("variables") if isinstance(sd, dict) else None
    if not vs:
        out.append(f"Type {tid} : « serie » doit contenir « variables »")
    for r in (sd.get("lignes") or []) if isinstance(sd, dict) else []:
        if not isinstance(r, dict) or not isinstance(r.get("valeurs", {}), dict):
            out.append(f"Type {tid} : une ligne de série doit être {{nom, valeurs}}")
    for v in vs or []:
        where = f"Type {tid}, série, variable {v.get('id')!r}"
        if not v.get("id") or not v.get("adresse"):
            out.append(f"{where} : « id » et « adresse » obligatoires")
        elif v["adresse"].partition(".")[0] not in (t.get("graphe") or {}):
            out.append(f"{where} : l'adresse {v['adresse']!r} vise une instance absente du graphe")
        if v.get("generateur") and v["generateur"] not in gens:
            out.append(f"{where} : générateur inconnu {v['generateur']!r}")
    return out


def _instance(pack, where: str, iid: str, inst: dict, graphe: dict, pile: list[str]) -> list[str]:
    node = pack.node_of(inst)
    if node is None:
        return [f"{where} : nœud inconnu {inst.get('noeud')!r}"]
    out = []
    for name, val in (inst.get("entrees") or {}).items():
        if name not in node.entrees:
            out.append(f"{where} : entrée inconnue {name!r} pour le nœud {node.id}")
            continue
        out += _entree(pack, f"{where}.{name}", iid, node.entrees[name], val, graphe, pile)
    if "etat" in inst and inst["etat"] not in ETATS:
        out.append(f"{where} : état invalide {inst['etat']!r}")
    for sub, st in (inst.get("etats") or {}).items():
        if sub not in (node.spec.get("elements") or {}):
            out.append(f"{where} : élément {sub!r} inconnu pour le nœud {node.id}")
        if st not in ETATS:
            out.append(f"{where} : état invalide {st!r} pour {sub!r}")
    return out


def _entree(pack, where: str, iid: str, spec: dict, val, graphe: dict, pile: list[str]) -> list[str]:
    if isinstance(val, dict) and "lien" in val:
        return _lien(pack, where, iid, val["lien"], graphe, pile)
    if isinstance(val, str) and val.startswith("$") and pack.token(val) is None:
        return [f"{where} : jeton inconnu {val!r}"]
    fichier = _fichier_image(spec, val)
    return [f"{where} : image introuvable {fichier!r}"] if fichier and not _image_existe(pack, fichier) else []


def _lien(pack, where: str, iid: str, lien, graphe: dict, pile: list[str]) -> list[str]:
    src, sortie = lien
    if src not in graphe:
        return [f"{where} : lien vers l'instance inconnue {src!r}"]
    if src in pile and iid in pile and pile.index(src) >= pile.index(iid):
        return [f"{where} : le lien vise {src!r}, évalué après {iid!r}"]
    snode = pack.node_of(graphe[src])
    if snode is not None and sortie not in (snode.spec.get("sorties") or {}):
        return [f"{where} : {src!r} n'a pas de sortie {sortie!r}"]
    return []


def _fichier_image(spec: dict, val) -> str | None:
    """Fichier image désigné par une valeur d'entrée (`IMAGE` : un chemin ; `FOND` : `{"type": "image", "fichier": …}`), sinon None."""
    if spec.get("type") == "IMAGE":
        return val if isinstance(val, str) and val else None
    if spec.get("type") == "FOND" and isinstance(val, dict) and val.get("type") == "image":
        return val.get("fichier") or None
    return None


def _image_existe(pack, rel) -> bool:
    p = pack.abspath(rel)
    return p is not None and p.is_file()


# --------------------------------------------------------------------------- styles
def _style(pack, sid: str, st: dict) -> list[str]:
    where = f"Style {sid}"
    out = [] if st.get("nom") else [f"{where} : « nom » obligatoire"]
    out += _portee(pack, where, st)
    out += _valeurs_style(pack, where, st)
    out += _etats_style(pack, where, st)
    out += [f"{where} : image introuvable {o['fichier']!r} (objet libre)" for o in st.get("objets") or []
            if isinstance(o, dict) and o.get("fichier") and not _image_existe(pack, o["fichier"])]
    return out


def _portee(pack, where: str, st: dict) -> list[str]:
    """Variante ou style de type : le type visé et le lien `variante_de` doivent exister."""
    if st.get("variante"):
        out = [f"{where} : variante d'un type inconnu {st.get('type')!r}"] if st.get("type") not in pack.types else []
        if st.get("variante_de"):
            out.append(f"{where} : une variante ne peut pas dépendre d'une autre variante")
        return out
    if st.get("variante_de"):
        parent = pack.styles.get(st["variante_de"])
        return [] if parent and parent.get("variante") else [f"{where} : « variante_de » ne désigne pas une variante ({st['variante_de']!r})"]
    if st.get("type") and st["type"] not in pack.types:
        return [f"{where} : type inconnu {st['type']!r}"]
    return []


def _type_du_style(pack, st: dict) -> tuple[str | None, dict | None]:
    """(identifiant, type) visé par un style ; (None, None) pour un style de portée « pack »."""
    from . import styles as sty
    tid = sty.type_of_style(pack, st)
    return tid, pack.types.get(tid or "")


def _entree_de_style(pack, t: dict, adr: str):
    """(spec de l'entrée, message d'erreur) pour l'adresse « instance.entrée » d'une valeur de style ; `.actif` désigne la case d'affichage."""
    iid, _, name = adr.partition(".")
    inst = t["graphe"].get(iid)
    if inst is None:
        return None, "vise une instance absente du type"
    node = pack.node_of(inst)
    if node is None:
        return None, "vise une instance dont le nœud est inconnu"
    if name == "actif" or (name.endswith(".actif") and name[:-len(".actif")] in (node.spec.get("elements") or {})):
        return None, None
    if name not in node.entrees:
        return None, f"vise une entrée inconnue du nœud {node.id}"
    return node.entrees[name], None


def _valeurs_style(pack, where: str, st: dict) -> list[str]:
    """Chaque valeur de style vise une entrée qui existe ; une image visée existe. Un style qui n'est lié à aucun type (portée « pack ») n'est pas contrôlé."""
    _, t = _type_du_style(pack, st)
    if t is None:
        return []
    out = []
    for adr, val in (st.get("valeurs") or {}).items():
        spec, erreur = _entree_de_style(pack, t, adr)
        if erreur:
            out.append(f"{where} : la valeur {adr!r} {erreur}")
        elif spec:
            fichier = _fichier_image(spec, val)
            if fichier and not _image_existe(pack, fichier):
                out.append(f"{where} : image introuvable {fichier!r} pour {adr!r}")
    return out


def _etats_style(pack, where: str, st: dict) -> list[str]:
    from .uimodel import element_keys
    tid, t = _type_du_style(pack, st)
    if t is None:
        return []
    cles = element_keys(pack, tid)
    out = []
    for cle, etat in (st.get("etats") or {}).items():
        if cle not in cles:
            out.append(f"{where} : l'état {cle!r} vise un élément absent du type")
        if etat not in ETATS:
            out.append(f"{where} : état invalide {etat!r} pour {cle!r}")
    return out
