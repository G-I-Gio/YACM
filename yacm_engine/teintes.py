"""Famille de couleur d'un dégradé (pour filtrer une grande bibliothèque) : la couleur moyenne des repères, rangée dans une teinte. Sans Qt ; jamais d'exception."""
from __future__ import annotations

import colorsys

from .degrade_edition import couleur_a, hex_valide
from .i18n import N_

FAMILLES = (("rouge", N_("Rouges")), ("orange", N_("Oranges")), ("jaune", N_("Jaunes")), ("vert", N_("Verts")), ("cyan", N_("Turquoises")), ("bleu", N_("Bleus")),
            ("violet", N_("Violets")), ("rose", N_("Roses")), ("neutre", N_("Gris, noirs et blancs")))
ECHANTILLONS = 16
_BORNES = ((15, "rouge"), (45, "orange"), (70, "jaune"), (165, "vert"), (200, "cyan"), (255, "bleu"), (300, "violet"), (345, "rose"))


def famille_couleur(couleur: str) -> str:
    """Famille d'une couleur `#rrggbb` : « neutre » si elle est presque grise, très sombre ou très claire."""
    h = hex_valide(couleur) or "#000000"
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    teinte, sat, val = colorsys.rgb_to_hsv(r, g, b)
    if sat < 0.15 or val < 0.12:
        return "neutre"
    deg = teinte * 360
    return next((nom for borne, nom in _BORNES if deg < borne), "rouge")


def famille_degrade(stops) -> str:
    """Famille de la couleur moyenne d'un dégradé (échantillonné sur sa longueur) ; « neutre » si les repères sont inutilisables."""
    try:
        valides = [s for s in stops if isinstance(s, dict) and hex_valide(s.get("couleur")) and isinstance(s.get("pos"), (int, float)) and s["pos"] == s["pos"]]
        if not valides:
            return "neutre"
        pts = [couleur_a(valides, k / (ECHANTILLONS - 1)) for k in range(ECHANTILLONS)]
        moy = [sum(int(c[i:i + 2], 16) for c in pts) // len(pts) for i in (1, 3, 5)]
        return famille_couleur("#%02x%02x%02x" % tuple(moy))
    except (TypeError, ValueError, KeyError, OverflowError):
        return "neutre"
