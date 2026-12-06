"""Couleurs unies nommées d'un pack (dossier `couleurs/`, pack puis utilisateur) : contrôle des entrées lues."""
from pathlib import Path

from PySide6.QtGui import QColor

from .i18n import tr


def valides(entrees: dict, erreurs: list) -> dict:
    """Garde les couleurs nommées dont la couleur est lisible (`#rrggbb`, mise en minuscules) ; les autres sont signalées dans `erreurs` et écartées."""
    ok = {}
    for cid, e in entrees.items():
        c = e.get("couleur")
        if isinstance(c, str) and QColor(c).isValid():
            e["couleur"] = c.strip().lower()
            if not isinstance(e.get("nom", ""), str):
                e["nom"] = cid                                 # un nom qui n'est pas du texte devient l'identifiant
            ok[cid] = e
        else:
            erreurs.append(tr("Couleur invalide {f} : « couleur » absente ou illisible", f=Path(e.get("_chemin", cid)).name))
    return ok
