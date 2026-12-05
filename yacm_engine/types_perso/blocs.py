"""Éléments « conteneur de blocs » d'un type personnel : lire et régler leurs modèles de blocs (lignes de champs) et leurs réglages (espacement, tailles de texte).
Le type garde la déclaration (`entrees.modeles`, `entrees.contexte`) ; les valeurs saisies sur les cartes sont des instances `{id, modele, actif, valeurs}` que le type ne touche pas :
retirer un modèle ou un champ laisse des valeurs orphelines, ignorées au rendu."""
from __future__ import annotations

import re
from copy import deepcopy

from ..noeuds.conteneur_blocs.lib import TYPES_CHAMP
from .ordre import depend_de, placer_avant

IDENTIFIANT = re.compile(r"[a-z0-9_]{1,40}")
COULEUR = re.compile(r"#[0-9a-fA-F]{6}")
REGLAGES = {"espacement": (0, 200, 12), "taille_max": (6, 200, 40), "taille_min": (6, 200, 24)}      # (minimum, maximum, défaut)


def est_conteneur(g: dict, iid: str) -> bool:
    return (g.get(iid) or {}).get("noeud") == "conteneur_blocs"


def sources_carte(g: dict, iid: str) -> list[tuple[str, str]]:
    """Éléments dont un champ de symboles peut suivre la valeur « comme sur la carte » : ceux qui donnent une valeur et ne lisent pas ce conteneur. [(identifiant, nom)]"""
    return [(i, f"{x.get('nom') or i}  ({i})") for i, x in g.items() if x.get("noeud") in ("image_choix", "texte_choix") and i != iid and not depend_de(g, i, {iid})]


def polices(pack) -> list[str]:
    """Les polices que l'on peut donner à un champ : celles du pack, puis celles du système."""
    from PySide6.QtGui import QFontDatabase
    fournies = sorted(pack.font_sources(), key=str.lower)
    return fournies + [f for f in QFontDatabase.families() if f not in fournies]


def lire_blocs(pack, type_id: str, iid: str) -> dict | None:
    """Ce que la fenêtre des modèles de blocs affiche : `modeles` (copie), `reglages`, `collections` [(identifiant, nom)], `sources` (voir `sources_carte`) ; None si l'élément n'est pas un conteneur."""
    g = pack.types[type_id]["graphe"]
    if not est_conteneur(g, iid):
        return None
    ent = g[iid].get("entrees") or {}
    return {"modeles": deepcopy(ent.get("modeles") or {}), "reglages": {k: ent.get(k, d) for k, (_, _, d) in REGLAGES.items()},
            "collections": [(cid, c.get("nom") or cid) for cid, c in sorted(pack.collections_def.items())], "sources": sources_carte(g, iid), "polices": polices(pack)}


def _style_champ(c: dict) -> None:
    if c.get("police") is not None and (not isinstance(c["police"], str) or len(c["police"]) > 100):
        raise ValueError("police de champ invalide")
    if c.get("couleur") and not COULEUR.fullmatch(c["couleur"]):
        raise ValueError(f"couleur invalide : {c['couleur']}")
    taille = c.get("taille", 1.0)
    if isinstance(taille, bool) or not isinstance(taille, (int, float)) or not 0.5 <= taille <= 3:
        raise ValueError("la taille relative d'un champ va de 0,5 à 3")


def _champ(pack, g: dict, iid: str, c: dict, pris: set) -> None:
    if not isinstance(c, dict):
        raise ValueError("un champ doit être un objet {id, type, ...}")
    t = c.get("type")
    if t not in TYPES_CHAMP:
        raise ValueError(f"type de champ inconnu : {t}")
    if t != "separateur":
        if not IDENTIFIANT.fullmatch(str(c.get("id", ""))) or c["id"] in pris:
            raise ValueError(f"identifiant de champ invalide ou en double : {c.get('id')}")
        pris.add(c["id"])
    if t == "symboles" and c.get("collection") not in pack.collections_def:
        raise ValueError(f"collection inconnue : {c.get('collection')}")
    if c.get("carte") and c["carte"] not in {i for i, _ in sources_carte(g, iid)}:
        raise ValueError(f"cet élément ne peut pas servir de « carte » ici : {c['carte']}")
    _style_champ(c)


def valider_modeles(pack, g: dict, iid: str, modeles: dict) -> None:
    """ValueError (message clair) si les modèles ne peuvent pas servir : au moins un modèle, des lignes non vides, champs au type connu, identifiants uniques, collections existantes."""
    if not modeles:
        raise ValueError("un conteneur a besoin d'au moins un modèle de bloc")
    for mid, m in modeles.items():
        if not isinstance(m, dict) or not IDENTIFIANT.fullmatch(str(mid)) or not str(m.get("nom", "")).strip():
            raise ValueError(f"modèle invalide (identifiant ou nom) : {mid}")
        lignes = m.get("lignes")
        if not isinstance(lignes, list) or not lignes or any(not isinstance(l, dict) or not isinstance(l.get("champs"), list) or not l["champs"] for l in lignes):
            raise ValueError(f"le modèle « {m['nom']} » a besoin d'au moins une ligne, et chaque ligne d'au moins un champ")
        pris: set = set()
        for ligne in lignes:
            for c in ligne["champs"]:
                _champ(pack, g, iid, c, pris)


def _contexte(m, iid: str, modeles: dict) -> None:
    """Les éléments que les champs suivent (`carte`) sont lus par le conteneur : lien dans `contexte`, évalués avant lui."""
    noms = {c["carte"] for mod in modeles.values() for l in mod["lignes"] for c in l["champs"] if c.get("carte")}
    m.g[iid]["entrees"]["contexte"] = {n: {"lien": [n, "valeur"]} for n in sorted(noms)}
    pile = list(m.typ.get("pile") or list(m.g))
    for n in noms:
        if n in pile and iid in pile:
            m.typ["pile"] = pile = placer_avant(m.g, pile, n, iid)


def regler_blocs(m, r: dict) -> None:
    """Réglage `blocs` de `regler_element` : {"modeles": {...}, "reglages": {espacement, taille_max, taille_min}} (l'un ou l'autre)."""
    iid = r["iid"]
    if not est_conteneur(m.g, iid):
        raise ValueError("cet élément n'est pas un conteneur de blocs")
    ent = m.g[iid].setdefault("entrees", {})
    if r["blocs"].get("modeles") is not None:
        modeles = deepcopy(r["blocs"]["modeles"])
        valider_modeles(m.pack, m.g, iid, modeles)
        ent["modeles"] = modeles
        _contexte(m, iid, modeles)
    reglages: dict = {}
    for k, v in (r["blocs"].get("reglages") or {}).items():
        if k not in REGLAGES:
            raise ValueError(f"réglage inconnu : {k}")
        mini, maxi, _ = REGLAGES[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not mini <= v <= maxi:
            raise ValueError(f"{k} : de {mini} à {maxi}")
        reglages[k] = v
    haut = reglages.get("taille_max", ent.get("taille_max", REGLAGES["taille_max"][2]))
    bas = reglages.get("taille_min", ent.get("taille_min", REGLAGES["taille_min"][2]))
    if bas > haut:
        raise ValueError("la taille minimale du texte dépasse la maximale")
    ent.update(reglages)


# ------------------------------------------------------------------ édition (utilisé par la fenêtre des modèles)
def identifiant_libre(base: str, pris) -> str:
    """Identifiant (lettres, chiffres, « _ ») tiré d'un nom, différent de ceux de `pris`."""
    import unicodedata
    brut = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode("ascii").lower()
    racine = re.sub(r"[^a-z0-9]+", "_", brut).strip("_")[:30] or "champ"
    cand, n = racine, 2
    while cand in pris:
        cand, n = f"{racine}_{n}", n + 1
    return cand


def champ_neuf(type_champ: str, libelle: str, modele: dict) -> dict:
    """Un champ neuf pour `modele` : identifiant stable tiré du libellé (renommer ensuite le libellé ne change pas l'identifiant, donc ne perd aucune valeur)."""
    if type_champ == "separateur":
        return {"type": "separateur"}
    pris = {c.get("id") for l in modele["lignes"] for c in l["champs"]}
    return {"id": identifiant_libre(libelle, pris), "type": type_champ, "libelle": libelle}


def modele_neuf(nom: str, modeles: dict) -> tuple[str, dict]:
    """(identifiant, modèle) : un modèle neuf d'une ligne avec un champ de texte."""
    modele = {"nom": nom, "lignes": []}
    modele["lignes"].append({"champs": [champ_neuf("texte", "Texte", modele)]})
    return identifiant_libre(nom, set(modeles)), modele
