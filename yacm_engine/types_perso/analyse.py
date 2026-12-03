"""Ce qu'un type personnel utilise (styles, nœuds, polices), avec quels packs il est compatible, et s'il peut servir."""
from __future__ import annotations


from .. import draw
from ..collections_pack import lire_jeton
from ..nodes import BUILTIN
from .fichiers import IMG_EXTS, _chaines, _polices, nettoyer


def styles_du_type(pack, type_id: str, variantes: list[str] | None = None) -> dict[str, dict]:
    """Styles qui appartiennent à un type : ses variantes (ou seulement celles de `variantes`), et les styles propres qui en dérivent (`variante_de`)."""
    res = {sid: st for sid, st in pack.styles.items() if st.get("type") == type_id and (variantes is None or sid in variantes)}
    changement = True
    while changement:
        changement = False
        for sid, st in pack.styles.items():
            if sid not in res and st.get("variante_de") in res:
                res[sid] = st
                changement = True
    return res


# --------------------------------------------------------------------------- dépendances
def _collections(pack, contenu: list) -> dict:
    """Les collections que le type (et ses styles) lit par « $collections.<id> », et celles qui manquent à ce pack."""
    colls = sorted({lire_jeton(s)[0] for c in contenu for s in _chaines(nettoyer(c)) if s.startswith("$collections.")})
    return {"collections": colls, "collections_absentes": [c for c in colls if c not in pack.collections_def]}


def dependances(pack, type_obj: dict, styles: list[dict] | None = None) -> dict:
    """Ce dont un type a besoin : `noeuds` (tous), `noeuds_pack` (propres au pack), `noeuds_absents`, `images`, `images_absentes`,
    `images_du_pack`, `polices`, `polices_absentes`, `collections` (listes partagées du pack qu'il lit) et `collections_absentes`."""
    noeuds = sorted({inst.get("noeud") for inst in (type_obj.get("graphe") or {}).values() if isinstance(inst, dict) and inst.get("noeud")})
    propres = [n for n in noeuds if n in pack.nodes and pack.nodes[n].dir.resolve().parent != BUILTIN.resolve()]
    contenu = [type_obj, *(styles or [])]
    images = sorted({s for c in contenu for s in _chaines(nettoyer(c))
                     if len(s) < 200 and "\n" not in s and s.lower().endswith(IMG_EXTS)})
    absentes = [i for i in images if not (pack.abspath(i) and pack.abspath(i).exists())]
    du_pack = [i for i in images if i not in absentes and pack.abspath(i) and pack.dir.resolve() in pack.abspath(i).resolve().parents]
    polices = sorted(set(p for c in contenu for p in _polices(nettoyer(c))))
    famille = draw.families()
    return {"noeuds": noeuds, "noeuds_pack": propres, "noeuds_absents": [n for n in noeuds if n not in pack.nodes], **_collections(pack, contenu),
            "images": images, "images_absentes": absentes, "images_du_pack": du_pack,
            "polices": polices, "polices_absentes": [p for p in polices if p not in famille]}


def compatibilite_auto(pack, dep: dict) -> dict:
    """« tous » si le type n'utilise que des nœuds du moteur et aucune ressource du pack ; sinon « pack » (réservé à ce pack)."""
    if dep["noeuds_pack"] or dep["images_du_pack"] or dep["collections"]:
        return {"mode": "pack", "packs": [pack.id]}
    return {"mode": "tous", "packs": []}


def compatible_avec(fiche: dict, pack_id: str) -> bool:
    c = (fiche or {}).get("compatible") or {}
    return c.get("mode", "tous") == "tous" or pack_id in (c.get("packs") or [])


# --------------------------------------------------------------------------- vérification au chargement
def verifier(pack, type_obj: dict, styles: list[dict]) -> tuple[list[str], list[str]]:
    """(raisons bloquantes, avertissements) d'un type personnel déjà résolu."""
    raisons: list[str] = []
    avert: list[str] = []
    fiche = type_obj.get("perso") or {}
    if not compatible_avec(fiche, pack.id):
        raisons.append(f"non prévu pour ce pack (réservé à : {', '.join((fiche.get('compatible') or {}).get('packs') or [])})")
    g = type_obj.get("graphe")
    if not isinstance(g, dict) or not g:
        raisons.append("graphe absent ou vide")
        return raisons, avert
    dep = dependances(pack, type_obj, styles)
    if dep["noeuds_absents"]:
        raisons.append("nœuds absents de ce pack : " + ", ".join(dep["noeuds_absents"]))
    if dep["collections_absentes"]:
        raisons.append("collections absentes de ce pack : " + ", ".join(dep["collections_absentes"]))
    for iid in type_obj.get("pile") or []:
        if iid not in g:
            raisons.append(f"« pile » cite l'instance inconnue {iid!r}")
    if dep["images_absentes"]:
        avert.append("images absentes : " + ", ".join(dep["images_absentes"][:5]) + (" …" if len(dep["images_absentes"]) > 5 else ""))
    if dep["polices_absentes"]:
        avert.append("polices absentes : " + ", ".join(dep["polices_absentes"]))
    return raisons, avert
