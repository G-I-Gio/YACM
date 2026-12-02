"""AVERTISSEMENT — outil propre au pack Warhammer Quest et à la V3.6 (dossier ref_v36). À ne PAS inclure dans une release publique du logiciel.

Migrateur des cartes V3.x (chemins `textes.x`, `apparence.couleurs.x`…) vers le format V4 (`valeurs: {"instance.entrée": …}`).

La table de correspondance n'est pas écrite à la main : elle est lue dans les manifestes des modules V3 (`champs`, `style`,
`calque` et leurs `lie`). Seuls quelques cas particuliers hérités de la V3 sont codés ici (voir EXTRAS).
"""
from __future__ import annotations

import copy

# module V3 -> nœud V4 (même nom d'entrée que `cle`, sauf mention)
TYPES = {"carte_standard": "standard", "carte_evenement": "evenement", "fiche_monstre": "monstre", "fiche_bestiaire": "bestiaire",
         "carte_piece": "piece", "carte_pouvoir": "pouvoir"}
NOEUDS = {"fond": "fond", "objets": "objets_libres", "cadre": "image_plein_cadre", "pastille_or": "piece_or",
          "restriction": "restriction_classe", "texte_fit": "texte_ajuste", "flux": "flux_texte",
          "monstres": "liste_monstres", "monstre_cadre": "image_plein_cadre", "monstre_niveau": "pastille_niveau",
          "monstre_stats": "tableau_monstres", "monstre_pieces": "pieces_monstres", "monstre_regles": "regles_monstre",
          "degrade_bas": "degrade_rect", "image_fixe": "image_fixe", "image_choix": "image_choix"}
# styles V3 sans équivalent direct (remplacés par des entrées explicites ci-dessous)
SKIP = {("degrade_bas", "degrade")}
# entrées V4 qui n'existent pas dans les manifestes V3 (rangées dans `apparence`) : (module, entrée) -> chemin V3
EXTRAS = {("restriction", "image"): "apparence.restriction_image", ("restriction", "opacite"): "apparence.restriction_opacite",
          ("monstre_pieces", "image"): "apparence.pastille_image", ("degrade_bas", "peinture"): "apparence.degrade_bas.peinture",
          ("image_fixe", "image"): "apparence.{id}"}


def _get(obj, path, default=None):
    cur = obj
    for k in path.split("."):
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return default
    return cur


def migrate(card: dict, data) -> dict:
    """`data` = objet Data de la V3 (types, modules, éléments). Renvoie la carte au format V4."""
    t = data.type_of(card.get("type"))
    vals: dict = {}
    etats: dict = {}
    for inst in t.get("modules", []):
        mod = data.modules[inst["module"]]
        iid = inst["id"]
        for ch in mod.champs():
            vals[f"{iid}.{ch['cle']}"] = copy.deepcopy(_get(card, ch.get("lie", "donnees.{id}." + ch["cle"]).replace("{id}", iid)))
        for st in mod.styles():
            if (inst["module"], st["cle"]) in SKIP:
                continue
            vals[f"{iid}.{st['cle']}"] = copy.deepcopy(_get(card, st["lie"].replace("{id}", iid)))
        cal = mod.m.get("calque")
        if cal and cal.get("zone"):
            vals[f"{iid}.zone"] = copy.deepcopy(_get(card, cal["zone"].replace("{id}", iid)))
        if cal and cal.get("image"):
            vals[f"{iid}.image"] = _get(card, cal["image"].replace("{id}", iid))
        for (m, name), path in EXTRAS.items():
            if m == inst["module"]:
                vals[f"{iid}.{name}"] = copy.deepcopy(_get(card, path.replace("{id}", iid)))
        if inst["module"] == "cadre":                       # V3 : « oui » sans image => image du modèle
            img = _get(card, "apparence.bordures") or data.params_of(card["type"], iid).get("image") \
                or (t.get("apparence_defaut") or {}).get("bordures")
            vals[f"{iid}.image"] = img
            vals[f"{iid}.actif"] = bool(_get(card, "apparence.bordures"))
        if inst["module"] == "pastille_or":                 # le champ V3 « valeur » est un texte, la zone un point
            pass
    # états des éléments et cases « actif »
    for key, state in data.elements(card).items():
        sp = data.element_specs(card["type"]).get(key) or {}
        owner = sp.get("instance", key)
        addr = key if key == owner else f"{owner}.{key}"
        etats[addr] = state
        if sp.get("actif") and state == "option" and key == owner:
            vals.setdefault(f"{owner}.actif", bool(_get(card, sp["actif"], sp.get("actif_defaut", True))))
    # `None` venant d'un chemin absent : on ne l'écrit pas (la valeur par défaut du nœud s'applique)
    vals = {k: v for k, v in vals.items() if v is not None or k.endswith((".taille", ".taille_lore", ".taille_regles", ".peinture"))}
    out = {"format": 4, "pack": "warhammer_quest", "type": TYPES.get(card.get("type"), card.get("type")),
           "valeurs": vals, "etats": etats, "objets": copy.deepcopy(card.get("objets", [])),
           "verrous": copy.deepcopy(card.get("verrous", {}))}
    if card.get("style_origine"):
        out["style_origine"] = copy.deepcopy(card["style_origine"])
    return out
