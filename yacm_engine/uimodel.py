"""Modèle d'interface d'un type de carte, déduit du graphe et des déclarations des nœuds (aucune dépendance à Qt).

Chaque entrée d'un nœud porte `expose` : « contenu » (onglet Contenu), « style » (onglet Style) ou « calque » (onglet Calques :
position et taille déplaçables). Une instance peut préciser `ui` : {libelle, section, ordre, champs: {entrée: surcharges}}.
"""
from __future__ import annotations

import copy

from .graph import pile_of


def _resolve(pack, v):
    if isinstance(v, str) and v.startswith("$"):
        return pack.token(v)
    return copy.deepcopy(v)


def params_of(pack, type_id: str, iid: str) -> dict:
    """Valeurs effectives des entrées d'une instance hors carte : graphe > défaut du nœud."""
    inst = pack.types[type_id]["graphe"][iid]
    node = pack.node_of(inst)
    if node is None:
        return {}
    out = {k: _resolve(pack, s.get("defaut")) for k, s in node.entrees.items()}
    out.update({k: _resolve(pack, v) for k, v in (inst.get("entrees") or {}).items()})
    return out


CATEGORIES_FIXES = ("contenu", "style", "calque")


def instances(pack, type_id: str, tout: bool = False) -> list[dict]:
    """Instances de l'interface, dans l'ordre d'affichage (`ui.ordre`, sinon ordre du graphe).
    Une instance peut déclarer `fixe` : une liste parmi « contenu », « style », « calque » dont les champs sont DÉFINITIFS (absents des onglets,
    donc non modifiables sur une carte). Ils restent modifiables dans l'éditeur de type (`pack.edition`) ou avec `tout=True`."""
    voir_tout = tout or type_id in pack.edition
    t = pack.types[type_id]
    graphe = t["graphe"]
    res = []
    for idx, iid in enumerate(pile_of(t)):
        inst = graphe[iid]
        node = pack.node_of(inst)
        if node is None:
            continue
        ui = inst.get("ui") or {}
        over = ui.get("champs") or {}
        champs, styles, calque = [], [], None
        for name, spec in node.entrees.items():
            expose = (inst.get("expose") or {}).get(name, spec.get("expose"))
            if not expose:
                continue
            if not voir_tout and expose in (inst.get("fixe") or ()):
                continue
            sp = {**{k: v for k, v in spec.items() if k not in ("type", "defaut", "expose", "calque")},
                  **(over.get(name) or {}), "cle": name, "lie": f"{iid}.{name}", "type_donnee": spec.get("type")}
            sp.setdefault("widget", "ligne")
            sp.setdefault("libelle", "{nom}")
            if "element" in sp:
                sp["element"] = f"{iid}.{sp['element']}"
            if expose == "contenu":
                champs.append(sp)
            elif expose == "style":
                sp.setdefault("section", None)
                styles.append(sp)
            elif expose == "calque":
                cal = spec.get("calque") if isinstance(spec.get("calque"), dict) else {}
                calque = {"zone": f"{iid}.{name}", "nom": cal.get("nom") or inst.get("nom") or node.nom,
                          "point": bool(cal.get("point") or cal.get("image")),
                          "image": f"{iid}.{cal['image']}" if cal.get("image") else None,
                          "redimensionnable": cal.get("redimensionnable", True), "liaison": inst.get("liaison"),
                          "rotation": f"{iid}.{cal['rotation']}" if cal.get("rotation") else None}
        if node.spec.get("actif_ui"):
            ou = "contenu" if (inst.get("emplacement") or {}).get("actif") == "contenu" else "style"      # où apparaît la case d'activation
            if voir_tout or ou not in (inst.get("fixe") or ()):
                a = dict(node.spec["actif_ui"])
                case = {"cle": "actif", "lie": f"{iid}.actif", "widget": a.get("widget", "case_actif"),
                        "libelle": (over.get("actif") or {}).get("libelle") or a.get("libelle", "{nom}"), "section": a.get("section"), "type_donnee": "BOOL", "element": iid}
                (champs if ou == "contenu" else styles).append(case)
        oc = [c for c in (ui.get("ordre_champs") or []) if isinstance(c, str)]
        if oc:                                                       # ordre des champs choisi dans l'engrenage ; les autres gardent leur place relative, à la suite
            champs.sort(key=lambda sp: oc.index(sp["cle"]) if sp["cle"] in oc else len(oc))
        res.append({"id": iid, "noeud": node.id, "nom": inst.get("nom") or node.nom, "node": node,
                    "section": ui.get("section"), "has_section": "section" in ui, "ordre": ui.get("ordre", 100 + idx),
                    "libelle": ui.get("libelle"), "champs": champs, "styles": styles, "calque": calque, "_i": idx})
    _finitions(res, graphe)
    res.sort(key=lambda r: (r["ordre"], r["_i"]))
    return res


def cles_table(inst: dict) -> list[str]:
    """Clés (une par ligne) de la table d'une instance `table_valeur`, dans l'ordre."""
    t = (inst.get("entrees") or {}).get("table") or {}
    return [str(l.get("cle", "")).strip() for l in (t.get("lignes") or []) if isinstance(l, dict)]


def selecteur_de(inst: dict) -> str | None:
    """Identifiant de l'élément dont la valeur sert de clé à cette instance `table_valeur` (son sélecteur), ou None."""
    lien = ((inst.get("entrees") or {}).get("cle") or {})
    lien = lien.get("lien") if isinstance(lien, dict) else None
    return lien[0] if lien else None


def _finitions(res: list[dict], graphe: dict) -> None:
    """Ce qui se règle après la construction des champs : les tables et saisies, et l'autorisation (⚙) de gérer la collection depuis la carte."""
    _tables_et_saisies(res, graphe)
    for r in res:
        if r["calque"] is None and r["node"].spec.get("deplacement_arc"):          # arc de cercle : se déplace à la souris (centre) ; la poignée du point de rotation règle centre, rayon, orientation
            iid, inst = r["id"], graphe[r["id"]]
            r["calque"] = {"zone": f"{iid}.centre_x", "nom": r["nom"], "point": False, "image": None, "redimensionnable": False, "liaison": inst.get("liaison"),
                           "rotation": None, "arc": {k: f"{iid}.{k}" for k in ("centre_x", "centre_y", "rayon", "orientation")},
                           "verrou": ("centre_x", "centre_y", "rayon", "orientation", "ouverture", "espacement", "cote", "taille_max", "taille_min")}      # réglages grisés quand l'élément est verrouillé
        if (graphe[r["id"]].get("ui") or {}).get("gestion_collection") is False:
            for c in r["champs"]:
                c["gestion_collection"] = False


def _tables_et_saisies(res: list[dict], graphe: dict) -> None:
    """Rôle de sélecteur : le champ de l'élément qui sert de clé à une table prend la saisie choisie (`saisie` de la table : libre, liste, numerique ; les clés de
    la table sont les choix ou les bornes). Un élément qui lit une table montre, dans Contenu, une ligne grisée « calculé d'après … » au lieu d'une saisie."""
    par_id = {r["id"]: r for r in res}
    for r in res:
        inst = graphe[r["id"]]
        if r["noeud"] == "table_valeur":
            cible = par_id.get(selecteur_de(inst) or "")
            saisie = inst.get("saisie") or "libre"
            cles = cles_table(inst)
            if cible is None or saisie == "libre" or not cles or cible["noeud"] == "texte_choix":
                continue
            champ = next((c for c in cible["champs"] if c.get("type_donnee") == "TEXTE" and c.get("widget") in ("ligne", "multiligne", "choix", "nombre")), None)
            if champ is None or champ.get("table_saisie"):             # plusieurs tables lisent le même sélecteur : la première (dans l'ordre du type) décide de la saisie
                continue
            champ["table_saisie"] = r["id"]
            try:
                nombres = [float(k) for k in cles]
            except ValueError:
                nombres = None
            if saisie == "numerique" and nombres and all(n == int(n) for n in nombres):
                champ.update(widget="nombre", min=int(min(nombres)), max=int(max(nombres)), liste_cles=cles)
            else:                                                   # clés non numériques : liste déroulante
                champ.update(widget="choix", options=[{"valeur": k, "libelle": k} for k in cles], defaut=cles[0])
    for r in res:
        inst = graphe[r["id"]]
        lus = []
        for v in (inst.get("entrees") or {}).values():
            lien = v.get("lien") if isinstance(v, dict) else None
            if lien and lien[0] in par_id and par_id[lien[0]]["noeud"] == "table_valeur" and lien[0] != r["id"]:
                lus.append(lien[0])
        if lus and r["noeud"] != "table_valeur":
            sel = selecteur_de(graphe[lus[0]])
            nom_sel = (par_id[sel]["nom"] if sel in par_id else "?")
            r["champs"].append({"cle": "_calcule", "lie": None, "widget": "info", "type_donnee": "TEXTE",
                                "libelle": "{nom} : calculé d'après « " + nom_sel + " »", "section": None})


def calques(pack, type_id: str) -> dict[str, dict]:
    """Éléments déplaçables : {instance: {zone, nom, point, image, redimensionnable, rotation}} dans l'ordre d'affichage."""
    return {i["id"]: i["calque"] for i in instances(pack, type_id) if i["calque"]}


def element_keys(pack, type_id: str) -> dict[str, dict]:
    """Tous les éléments qui ont un état : {clé: {instance, actif, actif_defaut, defaut}} (« flux.lore » pour un sous-élément)."""
    t = pack.types[type_id]
    out = {}
    for iid, inst in t["graphe"].items():
        node = pack.node_of(inst)
        if node is None:
            continue
        out[iid] = {"instance": iid, "actif": f"{iid}.actif", "actif_defaut": node.actif_defaut(),
                    "defaut": inst.get("etat") or node.etat_defaut()}
        for sub, sp in (node.spec.get("elements") or {}).items():
            out[f"{iid}.{sub}"] = {"instance": iid, "actif": f"{iid}.{sub}.actif", "actif_defaut": True,
                                   "defaut": (inst.get("etats") or {}).get(sub) or sp.get("defaut", "oui")}
    return out


def elements_of(pack, card: dict, style: dict | None = None) -> dict[str, str]:
    """États des éléments de la carte : défauts du graphe < style d'origine < états enregistrés dans la carte."""
    out = {k: sp["defaut"] for k, sp in element_keys(pack, card["type"]).items()}
    if style:
        out.update(style.get("etats") or {})
    out.update(card.get("etats") or {})
    return {k: (v if v in ("oui", "option", "non") else "option") for k, v in out.items()}


def el_on(pack, card: dict, key: str, style: dict | None = None) -> bool:
    st = elements_of(pack, card, style).get(key, "non")
    if st != "option":
        return st == "oui"
    sp = element_keys(pack, card["type"]).get(key) or {}
    return bool((card.get("valeurs") or {}).get(sp.get("actif"), sp.get("actif_defaut", True)))
