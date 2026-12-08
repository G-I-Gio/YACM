"""Entrées de palette lues dans un dossier (`degrades/`, `couleurs/`, mais aussi `styles/`…) : identifiant sûr, tri qui ne plante pas, contrôle des dégradés.
Un fichier mal écrit (ou venu d'un deck reçu) ne doit jamais empêcher le pack de se charger : il est signalé et écarté."""
from __future__ import annotations

import re
from pathlib import Path

from .i18n import tr

_COULEUR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


MAX_ID = 120


def id_sur(ident, repli: str) -> str:
    """L'identifiant d'une entrée : celui du fichier s'il est un simple nom (texte, sans séparateur de chemin ni `..`), sinon le nom du fichier.
    Un identifiant sert à fabriquer des chemins (copie dans un projet, suppression) : il ne doit jamais en sortir. Pas de caractère de contrôle, ni plus de 120 caractères."""
    if (isinstance(ident, str) and ident.strip() and len(ident) <= MAX_ID and not any(c in ident for c in "/\\") and ".." not in ident
            and not any(ord(c) < 32 for c in ident) and ident.strip() not in (".", "~")):
        return ident
    return repli


def identique(ancien: dict, obj: dict) -> bool:
    """Deux entrées (dégradé, couleur nommée) de même identifiant sont-elles la même ? (nom, repères, couleur)"""
    return (ancien.get("nom"), ancien.get("stops"), ancien.get("couleur")) == (obj.get("nom"), obj.get("stops"), obj.get("couleur"))


def mettre_a_part(res: dict, obj: dict, origin: str, stem: str) -> None:
    """`obj` porte l'identifiant d'une entrée déjà dans `res`, avec un autre contenu : il prend `<id>~userdata` ou `<id>~fichier` (numéroté s'il est lui-même pris : aucune entrée
    n'en écrase une autre), garde l'identifiant d'origine dans `_jumeau_de` (c'est ce signe, non la forme de l'identifiant, qui désigne un conflit) et un nom suivi de
    « (perso) » ou « (fichier) »."""
    ancien, base, n = res[obj["id"]], obj["id"], 1
    suffixe = "fichier" if origin == "FICHIER" else origin.lower()
    obj["_jumeau_de"] = base
    obj["id"] = f"{base}~{suffixe}"
    while obj["id"] in res:
        n += 1
        obj["id"] = f"{base}~{suffixe}{n}"
    if obj.get("nom") == ancien.get("nom"):
        obj["nom"] = f'{obj.get("nom", stem)} ({"perso" if origin == "USERDATA" else "fichier"})'


def cle_tri(e: dict) -> tuple:
    """Ordre d'affichage `(ordre, groupe, nom)` ; une valeur du mauvais type (liste, nombre à la place du texte…) ne fait pas échouer le tri."""
    ordre = e.get("ordre")
    ordre = ordre if isinstance(ordre, (int, float)) and not isinstance(ordre, bool) else 999
    return ordre, str(e.get("groupe", "")), str(e.get("nom", ""))


def _repere_valide(r) -> bool:
    pos = r.get("pos") if isinstance(r, dict) else None
    return (isinstance(pos, (int, float)) and not isinstance(pos, bool) and 0.0 <= pos <= 1.0
            and isinstance(r.get("couleur"), str) and bool(_COULEUR.match(r["couleur"].strip())))


def degrades_valides(entrees: dict, erreurs: list) -> dict:
    """Garde les dégradés qui ont au moins deux repères lisibles (`pos` de 0 à 1, `couleur` `#rgb`, `#rrggbb` ou `#aarrggbb`) ; les autres sont signalés
    dans `erreurs` et écartés. Un `nom` qui n'est pas du texte devient l'identifiant."""
    from . import recherche_palette                            # import tardif : ce module-là s'appuie sur celui-ci
    ok = {}
    for did, e in entrees.items():
        stops = e.get("stops")
        if isinstance(stops, list) and len(stops) >= 2 and all(_repere_valide(r) for r in stops):
            if not isinstance(e.get("nom", ""), str):
                e["nom"] = did
            recherche_palette.nettoyer_entree(e, lambda cle, f=Path(e.get("_chemin", did)).name: erreurs.append(
                tr("Dégradé {f} : « {c} » n'est pas valide (texte pour « groupe », liste de mots pour « tags ») ; la valeur est corrigée ou ignorée", f=f, c=cle)))
            ok[did] = e
        else:
            erreurs.append(tr("Dégradé invalide {f} : « stops » doit avoir au moins deux repères (pos de 0 à 1, couleur #rrggbb)", f=Path(e.get("_chemin", did)).name))
    return ok
