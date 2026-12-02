"""Nommage des cartes : nom visible (libre), identifiant stable et nom des fichiers exportés.

Une carte porte deux champs facultatifs à la racine : `nom` (libellé libre affiché dans la galerie) et `id` (identifiant court, créé une fois,
qui ne change ni au renommage ni au déplacement). Le fichier de la carte dans le projet ne bouge jamais : seul le nom d'EXPORT est calculé,
à partir d'un modèle `{pos}` (rang dans le deck, complété par des zéros), `{nom}` (nom de la carte simplifié), `{id}` (identifiant).

Modèles : une liste commune à tous les packs (`MODELES`), que le pack peut compléter en choisissant son format par défaut dans
`pack.json` → `export.nommage` (la clé d'un modèle commun, ou un modèle libre écrit avec les trois mots ci-dessus). Rien ici ne dépend d'un pack.
"""
from __future__ import annotations

import hashlib
import re
import secrets
import string

from .fichiers import nom_sur

ALPHABET = string.digits + string.ascii_lowercase
LONGUEUR_ID = 6
LONGUEUR_NOM = 40
MODELE_DEFAUT = "pos_nom_id"

MODELES: dict[str, str] = {            # clé -> modèle (les libellés lisibles sont dans l'interface, traduits)
    "pos_nom_id": "{pos}_{nom}_{id}",
    "pos_nom": "{pos}_{nom}",
    "nom_id": "{nom}_{id}",
    "nom": "{nom}",
}
MOTS = {"pos", "nom", "id"}


def nouvel_id() -> str:
    """Identifiant court aléatoire (6 caractères a-z 0-9) : environ deux milliards de valeurs, sans compteur à tenir."""
    return "".join(secrets.choice(ALPHABET) for _ in range(LONGUEUR_ID))


def id_stable(nom_fichier: str) -> str:
    """Identifiant de repli d'une carte qui n'en a pas encore (carte antérieure à cette fonction) : dérivé du nom de son fichier, donc le même à
    chaque lecture, sans rien écrire. Il est enregistré avec la carte à sa prochaine sauvegarde."""
    h = int(hashlib.sha1(str(nom_fichier).encode("utf-8")).hexdigest(), 16)
    out = []
    for _ in range(LONGUEUR_ID):
        h, r = divmod(h, len(ALPHABET))
        out.append(ALPHABET[r])
    return "".join(out)


def modele_valide(texte) -> bool:
    """Un modèle libre doit être un texte qui emploie au moins `{nom}` ou `{id}` (sinon tous les fichiers porteraient le même nom) et aucun autre mot."""
    if not isinstance(texte, str) or not texte.strip():
        return False
    mots = re.findall(r"\{([^{}]*)\}", texte)
    reste = re.sub(r"\{[^{}]*\}", "", texte)
    return set(mots) <= MOTS and bool({"nom", "id"} & set(mots)) and "{" not in reste and "}" not in reste


def modele_du_pack(pack) -> str:
    """Clé (`MODELES`) ou modèle libre déclaré par le pack ; à défaut ou si invalide : le modèle par défaut."""
    brut = ((getattr(pack, "manifest", None) or {}).get("export") or {}).get("nommage")
    if isinstance(brut, str) and (brut in MODELES or modele_valide(brut)):
        return brut
    return MODELE_DEFAUT


def texte_du_modele(modele: str) -> str:
    """Modèle (clé ou texte libre) -> texte à `{mots}`."""
    return MODELES.get(modele) or (modele if modele_valide(modele) else MODELES[MODELE_DEFAUT])


def largeur_pos(total: int) -> int:
    return max(2, len(str(max(0, int(total)))))


def nom_export(modele: str, pos: int, total: int, nom: str, ident: str) -> str:
    """Nom (sans extension) d'une carte exportée. `pos` = rang dans le deck (à partir de 1), `total` = nombre de cartes du deck."""
    texte = texte_du_modele(modele)
    valeurs = {"pos": f"{pos:0{largeur_pos(total)}d}", "nom": nom_sur(nom, "carte", LONGUEUR_NOM), "id": nom_sur(ident, "x", LONGUEUR_ID + 4)}
    sortie = re.sub(r"\{(pos|nom|id)\}", lambda m: valeurs[m.group(1)], texte)
    return re.sub(r"_+", "_", sortie).strip("_") or valeurs["id"]
