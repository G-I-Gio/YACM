"""Entrées de palette lues dans un dossier (`degrades/`, `couleurs/`, mais aussi `styles/`…) : identifiant sûr, tri qui ne plante pas, contrôle des dégradés.
Un fichier mal écrit (ou venu d'un deck reçu) ne doit jamais empêcher le pack de se charger : il est signalé et écarté."""
from __future__ import annotations

import re
from pathlib import Path

from .i18n import tr

_COULEUR = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")


def id_sur(ident, repli: str) -> str:
    """L'identifiant d'une entrée : celui du fichier s'il est un simple nom (texte, sans séparateur de chemin ni `..`), sinon le nom du fichier.
    Un identifiant sert à fabriquer des chemins (copie dans un projet, suppression) : il ne doit jamais en sortir."""
    if isinstance(ident, str) and ident.strip() and not any(c in ident for c in "/\\\0") and ".." not in ident and ident.strip() not in (".", "~"):
        return ident
    return repli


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
