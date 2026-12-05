"""Opérations sur la liste de blocs d'un conteneur, indépendantes de Qt : le modèle (JSON du type) décrit les blocs, la carte ne garde que des instances `{id, modele, actif, valeurs}`."""
from __future__ import annotations

import secrets
from copy import deepcopy

TYPES_CHAMP = ("texte", "texte_riche", "symboles", "separateur")


def champs(modele: dict):
    """Tous les champs d'un modèle, ligne après ligne."""
    for ligne in modele.get("lignes", []):
        yield from ligne.get("champs", [])


def valeur_defaut(champ: dict):
    if champ["type"] == "symboles":
        return list(champ.get("defaut", []))
    return champ.get("defaut", "")


def identifiant_neuf(blocs) -> str:
    """Identifiant stable (court, aléatoire) qu'aucun des `blocs` n'a déjà."""
    pris = {b.get("id") for b in blocs}
    while (iid := secrets.token_hex(3)) in pris:
        pass
    return iid


def nouveau(modeles: dict, modele: str, blocs=()) -> dict:
    """Une instance neuve : identifiant stable (court, aléatoire, unique parmi `blocs`) et valeurs par défaut du modèle."""
    if modele not in modeles:
        raise ValueError(modele)
    valeurs = {c["id"]: valeur_defaut(c) for c in champs(modeles[modele]) if c.get("id") and c["type"] != "separateur"}
    return {"id": identifiant_neuf(blocs), "modele": modele, "actif": True, "valeurs": valeurs}


def operer(blocs: list, action: str, bloc_id: str | None = None, modeles: dict | None = None, modele: str | None = None) -> list:
    """Renvoie la nouvelle liste après `action` : add, del, copy, up, down, toggle. Les autres blocs ne bougent pas, les identifiants restent stables."""
    res = deepcopy(blocs)
    if action == "add":
        res.append(nouveau(modeles or {}, modele or "", res))
        return res
    i = next((k for k, b in enumerate(res) if b.get("id") == bloc_id), None)
    if i is None:
        return res
    if action == "del":
        res.pop(i)
    elif action == "copy":
        res.insert(i + 1, {**deepcopy(res[i]), "id": identifiant_neuf(res)})
    elif action == "up" and i > 0:
        res[i - 1], res[i] = res[i], res[i - 1]
    elif action == "down" and i + 1 < len(res):
        res[i + 1], res[i] = res[i], res[i + 1]
    elif action == "toggle":
        res[i]["actif"] = not res[i].get("actif", True)
    return res


def references(blocs: list, modeles: dict, collection: str) -> set:
    """Valeurs d'une collection citées par les blocs (pour refuser de supprimer une entrée utilisée, et pour emporter les entrées dans un fichier)."""
    out = set()
    for b in blocs or []:
        for c in champs(modeles.get(b.get("modele"), {})):
            if c["type"] == "symboles" and c.get("collection") == collection:
                cles = (b.get("valeurs") or {}).get(c.get("id"), [])
                out |= {str(v) for v in (cles if isinstance(cles, list) else []) if not str(v).startswith("@")}
    return out
