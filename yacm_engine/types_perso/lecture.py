"""Lecture d'un élément du type pour l'éditeur : catégories, libellés, sélecteurs, valeurs."""
from __future__ import annotations

from pathlib import Path

from ..collections_pack import lire_jeton
from .blocs import lire_blocs
from .ordre import auxiliaires, auxiliaires_de, depend_de


def categories_element(pack, type_id: str, iid: str) -> list[str]:
    """Catégories (« contenu », « style », « calque ») dont l'élément a au moins un champ : celles qu'on peut déclarer modifiables ou définitives."""
    from ..uimodel import instances
    siens = {iid} | auxiliaires_de(pack.types[type_id]["graphe"], iid)         # l'élément de service compte : la liste d'un texte prédéfini est son champ « contenu »
    cats = set()
    for i in instances(pack, type_id, tout=True):
        if i["id"] in siens:
            cats |= {c for c, plein in (("contenu", i["champs"]), ("style", i["styles"]), ("calque", i["calque"])) if plein}
    return [c for c in ("contenu", "style", "calque") if c in cats]


WIDGETS_LIBELLE = {"ligne": "saisie", "multiligne": "saisie", "riche": "texte riche", "nombre": "nombre", "choix": "liste", "case": "case", "case_actif": "case d'affichage",
                   "case_image": "case d'affichage", "peinture": "couleur", "contour": "contour", "police": "police", "taille_auto": "taille", "interligne_auto": "interligne",
                   "decimal": "valeur", "pourcentage": "pourcentage", "pastille": "valeur", "ligne_option": "saisie"}


def libelles_element(pack, type_id: str, iid: str) -> list[dict]:
    """Textes affichés d'un élément (titres des champs, libellé de la case d'activation) : {cle, onglet, genre, defaut, actuel}.
    `defaut` = le texte sans réglage de l'utilisateur, `actuel` = celui qui s'affiche, `{nom}` étant remplacé par le nom de l'élément."""
    from ..uimodel import instances
    inst = pack.types[type_id]["graphe"][iid]
    nom = inst.get("nom") or iid
    over = ((inst.get("ui") or {}).get("champs")) or {}
    ui = next((i for i in instances(pack, type_id, tout=True) if i["id"] == iid), None)
    if ui is None:
        return []
    out = []
    for onglet, specs in (("contenu", ui["champs"]), ("style", ui["styles"])):
        for sp in specs:
            cle, widget = sp["cle"], sp.get("widget")
            if widget == "format" or sp.get("libelle") in (None, ""):
                continue
            if cle == "actif":
                brut = (ui["node"].spec.get("actif_ui") or {}).get("libelle", "{nom}")
            else:
                brut = (ui["node"].entrees.get(cle) or {}).get("libelle", "{nom}")
            out.append({"cle": cle, "onglet": onglet, "genre": WIDGETS_LIBELLE.get(widget, cle), "defaut": brut.replace("{nom}", nom),
                        "actuel": (over.get(cle) or {}).get("libelle", sp["libelle"]).replace("{nom}", nom)})
    return out


def selecteurs_possibles(pack, type_id: str, iid: str) -> list[tuple[str, str]]:
    """Éléments qui peuvent servir de sélecteur à la table de `iid` : ceux qui ont un texte en sortie, hors l'élément lui-même, ses éléments de service,
    les tables, et tout ce qui lit déjà cet élément (ce serait un cycle). [(identifiant, nom)]"""
    g = pack.types[type_id]["graphe"]
    aux = auxiliaires(g)
    propres = {iid} | {a for a in g if a.startswith(iid + "_")}
    out = []
    for i, inst in g.items():
        node = pack.node_of(inst)
        if node is None or i in aux or i in propres or "texte" not in (node.spec.get("sorties") or {}) or node.id == "table_valeur":
            continue
        if depend_de(g, i, propres):
            continue
        out.append((i, f"{inst.get('nom') or node.nom}  ({i})"))
    return out


def _aide(g: dict, iid: str, suffixe: str, noeud: str) -> str | None:
    """L'élément de service `<iid><suffixe>` (table, choix) s'il existe et est de ce nœud."""
    a = iid + suffixe
    return a if a in g and g[a].get("noeud") == noeud else None


def _nom_texte_libre(options: list) -> str | None:
    """Le nom du choix « texte libre » d'une liste, s'il y en a un."""
    return next((str(o.get("libelle") or o.get("valeur")) for o in options if o.get("libre")), None)


def _choix_collection(pack, cible: str, jeton: str, genre: str) -> dict:
    """Liste dont les choix viennent d'une collection du pack : ils ne se modifient pas ici (fenêtre de la collection) ; `collection` décrit la source."""
    cid, autre = lire_jeton(jeton)
    col = pack.collection(cid)
    if col is None:
        return {"cible": cible, "genre": genre, "options": [], "libre": None, "collection": {"id": cid, "nom": cid, "droits": {}, "manquante": True, "peut_gerer": False}}
    opts = [dict(o) for o in col["entrees"] if not o.get("libre") and not o.get("masque")]
    for o in opts:
        chemin = pack.abspath(o["image"]) if o.get("image") else None
        o["apercu"] = str(chemin) if chemin is not None and Path(chemin).is_file() else None
    libre = (col["autre"] if autre is None else autre) or None                  # le choix « Autre… » de cet élément : celui de la collection, ou son propre réglage
    return {"cible": cible, "genre": genre, "options": opts, "libre": libre,
            "collection": {"id": cid, "nom": col["nom"], "droits": col["droits"], "manquante": False, "peut_gerer": bool(pack.user), "autre": col["autre"]}}


def choix_de(pack, type_id: str, iid: str) -> dict | None:
    """Les choix d'une liste, qu'ils soient écrits dans l'élément (`_choix_de`) ou fournis par une collection du pack (clé `collection`, avec `gestion` : la carte peut-elle l'ouvrir ?)."""
    g = pack.types[type_id]["graphe"]
    cible = _aide(g, iid, "_sel", "texte_choix") or (iid if g[iid].get("noeud") in ("image_choix", "texte_choix") else None)
    brut = ((g.get(cible) or {}).get("entrees") or {}).get("options")
    if isinstance(brut, str) and brut.startswith("$collections."):
        res = _choix_collection(pack, cible, brut, "image" if g[cible]["noeud"] == "image_choix" else "texte")
        res["collection"]["gestion"] = (g[iid].get("ui") or {}).get("gestion_collection") is not False
        return res
    return _choix_de(pack, type_id, iid)


def _choix_de(pack, type_id: str, iid: str) -> dict | None:
    """Les choix d'une liste (texte prédéfini : l'élément de service ; image au choix : l'élément lui-même) : {cible, genre, options}."""
    g = pack.types[type_id]["graphe"]
    aide = _aide(g, iid, "_sel", "texte_choix")
    cible = aide or (iid if g[iid].get("noeud") in ("image_choix", "texte_choix") else None)
    if cible is None:
        return None
    toutes = [o for o in ((g[cible].get("entrees") or {}).get("options") or []) if isinstance(o, dict)]
    opts = [dict(o) for o in toutes if not o.get("libre")]
    libre = _nom_texte_libre(toutes)
    for o in opts:
        if o.get("image"):
            chemin = pack.abspath(o["image"])
            o["apercu"] = str(chemin) if chemin is not None and Path(chemin).is_file() else None          # pour l'aperçu dans la fenêtre de l'engrenage
    return {"cible": cible, "genre": "image" if g[cible]["noeud"] == "image_choix" else "texte", "options": opts, "libre": libre} if opts else None


def lire_element(pack, type_id: str, iid: str, variante: str | None = None) -> dict:
    """Réglages d'un élément pour la fenêtre de l'engrenage : nom, catégories disponibles, catégories définitives, verrou de calque de la variante."""
    inst = pack.types[type_id]["graphe"][iid]
    st = pack.styles.get(variante) or {}
    verrous = st.get("verrous") if isinstance(st.get("verrous"), dict) else {}
    node = pack.node_of(inst)
    g = pack.types[type_id]["graphe"]
    tab = _aide(g, iid, "_tab", "table_valeur")
    table = None
    if tab:
        ti = g[tab]
        sel = ti.get("entrees", {}).get("cle", {}).get("lien", [None])[0]
        table = {"cible": tab, "table": (ti.get("entrees") or {}).get("table") or {}, "colonne": (ti.get("entrees") or {}).get("colonne") or "",
                 "saisie": ti.get("saisie") or "libre", "selecteur": (g.get(sel) or {}).get("nom") or sel, "selecteur_id": sel,
                 "candidats": selecteurs_possibles(pack, type_id, iid)}
    return {"id": iid, "nom": inst.get("nom") or iid, "blocs": lire_blocs(pack, type_id, iid), "table": table, "choix": choix_de(pack, type_id, iid), "categories": categories_element(pack, type_id, iid), "libelles": libelles_element(pack, type_id, iid),
            "case_actif": bool(node and node.spec.get("actif_ui")),
            "etat": inst.get("etat") if inst.get("etat") in ("oui", "option", "non") else (node.etat_defaut() if node else "oui"),
            "emplacement_actif": "contenu" if (inst.get("emplacement") or {}).get("actif") == "contenu" else "style",
            "ordre_champs": [l["cle"] for l in libelles_element(pack, type_id, iid) if l["onglet"] == "contenu"],
            "fixe": [c for c in (inst.get("fixe") or []) if c in ("contenu", "style", "calque")], "verrou": bool(verrous.get(iid, True))}          # sans mention, un calque est verrouillé


def resume_element(pack, type_id: str, iid: str, variante: str | None = None) -> dict:
    """Ce qu'il faut savoir d'un élément sans ouvrir ses réglages : genre et nombre de choix, choix « Autre… », table (lignes, colonnes),
    ce qui est définitif (`fixe` : les catégories contenu / style / calque ; `tout_fixe` : toutes celles que l'élément a), état par défaut s'il n'est pas « toujours affiché »."""
    info = lire_element(pack, type_id, iid, variante)
    ch, tab = info["choix"], info["table"]
    fixe, dispo = set(info["fixe"]), set(info["categories"])
    return {"genre": ch["genre"] if ch else None, "n": len(ch["options"]) if ch else 0, "autre": bool(ch and ch.get("libre")),
            "table": (len(tab["table"].get("lignes", [])), len(tab["table"].get("colonnes", []))) if tab else None,
            "fixe": [c for c in ("contenu", "style", "calque") if c in fixe], "tout_fixe": bool(fixe and dispo <= fixe),
            "etat": info["etat"] if info["etat"] in ("option", "non") else None}
