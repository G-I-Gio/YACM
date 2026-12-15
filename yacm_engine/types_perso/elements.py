"""Ajout et suppression des éléments d'un type personnel."""
from __future__ import annotations

from pathlib import Path

from .analyse import styles_du_type
from .fichiers import _ecrire, fichiers_slug, nettoyer
from .liaisons import nettoyer_liaisons
from .modification import modifier_type
from .ordre import auxiliaires_de


def _valeurs_defaut_bloc(pack, type_id: str, iid: str) -> dict:
    """Réglages d'un élément que les variantes doivent porter pour qu'on puisse le déplacer et le régler : position ou zone, couleur, police, tailles automatiques."""
    from .. import styles as sty
    from ..uimodel import instances, params_of
    mm = sty.managed_map(pack, type_id)
    p = params_of(pack, type_id, iid)
    cal = next((i["calque"] for i in instances(pack, type_id, tout=True) if i["id"] == iid and i["calque"]), None)
    nom_calque = cal["zone"].partition(".")[2] if cal and not cal.get("arc") else "zone"
    out = {}
    for adr in mm:
        i, _, nom = adr.partition(".")
        if i != iid:
            continue
        if nom in (nom_calque, "zone") and p.get(nom) is not None:
            out[adr] = list(p[nom])
        elif nom == "peinture":
            out[adr] = {"type": "couleur", "couleur": "#000000"}
        elif nom == "police" or nom.startswith("police_"):
            out[adr] = pack.defauts.get("police") or ""
        elif nom == "taille" or nom.startswith("taille_"):
            out[adr] = None
    return out


def _completer_variantes(pack, type_id: str, iid: str, seulement_si_zone_absente: bool = False) -> bool:
    """Écrit dans chaque variante du type les réglages manquants du bloc `iid` ; renvoie True si un fichier a changé."""
    defauts = _valeurs_defaut_bloc(pack, type_id, iid)
    if not defauts:
        return False
    change = False
    for sid, st in styles_du_type(pack, type_id).items():
        if not st.get("variante") or not st.get("_chemin"):
            continue
        vals = st.get("valeurs") or {}
        manque = {a: v for a, v in defauts.items() if a not in vals}
        if not manque or (seulement_si_zone_absente and f"{iid}.zone" in vals):
            continue
        neuf = nettoyer(st)
        neuf["valeurs"] = {**vals, **manque}
        _ecrire(Path(st["_chemin"]), neuf)
        change = True
    return change


def reparer_blocs(pack, type_id: str) -> None:
    """Un bloc dont la zone n'est enregistrée dans aucune variante ne se déplace pas : on l'y écrit (cas des blocs ajoutés avant ce correctif)."""
    if any([_completer_variantes(pack, type_id, iid, True) for iid in list(pack.types[type_id]["graphe"])]):
        pack.reload()


def valeurs_du_format(pack, type_id: str) -> dict:
    """Réponses réservées `format_*` déduites du format du type, pour que les recettes proposent des valeurs adaptées à la carte (ex. un arc centré sur la carte)."""
    try:
        larg, haut = (float(x) for x in pack.format_of(type_id))
    except (TypeError, ValueError):
        larg, haut = (float(x) for x in pack.format)
    rayon = round(larg * 0.55)
    return {"format_l": round(larg), "format_h": round(haut), "format_cx": round(larg / 2), "format_rayon": rayon,
            "format_cy": round(haut * 0.3 + rayon), "format_taille": max(12, round(larg / 10))}


def ajouter_element(pack, type_id: str, recette_id: str, reponses: dict | None = None) -> str:
    """Ajoute au type personnel l'élément décrit par une recette de la bibliothèque (voir `recettes`), dans toutes ses variantes, juste sous les objets du dessus.
    `reponses` : les réponses aux questions de la recette (le nom, des choix, un fichier image…). Une version de sécurité du type est faite d'abord ;
    renvoie l'identifiant du premier élément créé (celui qu'on voit)."""
    from .. import recettes as rc
    rec = rc.charger(pack).get(recette_id)
    if rec is None:
        raise ValueError(f"recette inconnue : {recette_id}")
    reponses = dict(reponses or {})
    nom = (reponses.get("nom") or "").strip()
    if not nom:
        raise ValueError("le nom est obligatoire")
    reponses.update(valeurs_du_format(pack, type_id), nom=nom)
    with modifier_type(pack, type_id, f"avant ajout {nom}") as m:
        g, typ = m.g, m.typ
        base = fichiers_slug(nom)
        iid, n = base, 2
        while any(k == iid or k.startswith(iid + "_") for k in g):
            iid, n = f"{base}_{n}", n + 1
        ordre = 1 + max([int(((i.get("ui") or {}).get("ordre")) or 0) for i in g.values() if isinstance(i, dict)] + [0])
        reponses = rc.preparer_collections(rec, rc.preparer(rec, reponses, m.dossier, iid, g), m.pack)                  # copie les images choisies dans le dossier du type (avant tout changement)
        neuves = rc.instancier(rec, iid, reponses, ordre)
        manque = [i["noeud"] for i in neuves.values() if i["noeud"] not in pack.nodes]
        if manque:
            raise ValueError(f"cette recette a besoin du nœud « {manque[0]} » qui n'existe pas ici")
        pile = list(typ.get("pile") or list(g))
        for cle, inst in neuves.items():
            g[cle] = inst
            pile.insert(pile.index("objets_dessus"), cle) if "objets_dessus" in pile else pile.append(cle)
        typ["pile"] = pile
    for cle in neuves:
        _completer_variantes(pack, type_id, cle)
    pack.reload()
    return iid


def ajouter_bloc(pack, type_id: str, nom: str, genre: str = "texte") -> str:
    """Ancienne entrée (texte « texte » ou « riche ») : une recette de la bibliothèque."""
    cible = {"texte": "texte_libre", "riche": "texte_riche"}.get(genre)
    if cible is None:
        raise ValueError(f"genre de bloc inconnu : {genre}")
    return ajouter_element(pack, type_id, cible, {"nom": nom})


def ajouter_bloc_texte(pack, type_id: str, nom: str) -> str:
    return ajouter_bloc(pack, type_id, nom, "texte")


def supprimer_bloc(pack, type_id: str, iid: str) -> None:
    """Retire un élément du type personnel (graphe, pile, et réglages de ses variantes), avec ses éléments de service. Les cartes déjà créées gardent leurs valeurs, devenues sans effet."""
    with modifier_type(pack, type_id, f"avant suppression {iid}") as m:
        g = m.g
        if iid not in g:
            raise ValueError(f"élément inconnu : {iid}")
        retires = {iid} | auxiliaires_de(g, iid)
        _verifier_retrait(g, retires)
        for r in retires:
            g.pop(r, None)
        m.typ["pile"] = [i for i in (m.typ.get("pile") or []) if i not in retires]
        nettoyer_liaisons(m.typ)
        m.sur_styles(lambda st: _oublier_dans_style(st, retires))


def _verifier_retrait(g: dict, retires: set) -> None:
    if len(g) - len(retires) < 1:
        raise ValueError("un type doit garder au moins un élément")
    for autre, inst in g.items():                       # un élément lu par un autre ne se retire pas : le lien casserait
        if autre in retires:
            continue
        for v in (inst.get("entrees") or {}).values():
            lien = v.get("lien") if isinstance(v, dict) else None
            if lien and lien[0] in retires:
                raise ValueError(f"« {g[autre].get('nom') or autre} » lit « {g[lien[0]].get('nom') or lien[0]} » : retirez d'abord cet élément-là")


def _oublier_dans_style(st: dict, retires: set) -> None:
    st["valeurs"] = {a: v for a, v in (st.get("valeurs") or {}).items() if a.partition(".")[0] not in retires}
    st["etats"] = {a: v for a, v in (st.get("etats") or {}).items() if a.partition(".")[0] not in retires and a not in retires}
    if st.get("ordre_calques"):
        st["ordre_calques"] = [i for i in st["ordre_calques"] if i not in retires]
    if isinstance(st.get("verrous"), dict):
        for r in retires:
            st["verrous"].pop(r, None)
