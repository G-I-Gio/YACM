"""Aimantation (sans interface) : grille optionnelle et repères sur lesquels un élément qu'on déplace ou qu'on redimensionne vient « coller ».

Tout se calcule en coordonnées de dessin (celles des champs X, Y, L, H). Les repères viennent, par ordre de priorité décroissante, des autres
éléments, de la carte (bords, milieu, zone de sécurité), puis de la grille. À priorité égale, le plus proche l'emporte."""
from __future__ import annotations

ELEMENT, CARTE, GRILLE = 0, 1, 2
PAS_MIN_PX = 0.5


def pas_en_px(pas: float, unite: str, px_par_mm: float) -> float:
    """Pas de grille en pixels de carte (`unite` : « mm » ou « px »), jamais inférieur à une demi-unité."""
    return max(PAS_MIN_PX, float(pas) * px_par_mm if unite == "mm" else float(pas))


def multiple_proche(valeur: float, pas: float, origine: float = 0.0) -> float:
    return origine + round((valeur - origine) / pas) * pas


def lignes_grille(pas: float, longueur: float) -> list[float]:
    """Positions des lignes d'une grille de pas `pas` entre 0 et `longueur` (bords compris quand ils tombent juste)."""
    n = int(longueur / pas + 1e-9)
    return [i * pas for i in range(n + 1)]


def reperes_carte(largeur: float, hauteur: float) -> tuple[list, list]:
    """Repères de la carte : bords et milieu, avec leur priorité."""
    return ([(0.0, CARTE), (largeur / 2, CARTE), (float(largeur), CARTE)],
            [(0.0, CARTE), (hauteur / 2, CARTE), (float(hauteur), CARTE)])


def reperes_securite(largeur: float, hauteur: float, retrait: float) -> tuple[list, list]:
    """Les deux bords de la zone de sécurité (retrait `retrait` à l'intérieur de la carte) sur chaque axe."""
    return ([(retrait, CARTE), (largeur - retrait, CARTE)], [(retrait, CARTE), (hauteur - retrait, CARTE)])


def reperes_boites(boites) -> tuple[list, list]:
    """Repères des autres éléments (bords et milieu de chaque rectangle (x, y, l, h))."""
    xs, ys = [], []
    for x, y, w, h in boites:
        xs += [(x, ELEMENT), (x + w / 2, ELEMENT), (x + w, ELEMENT)]
        ys += [(y, ELEMENT), (y + h / 2, ELEMENT), (y + h, ELEMENT)]
    return xs, ys


def _meilleur(candidats, cibles, seuil):
    best = None
    for c in candidats:
        for v, prio in cibles:
            d = v - c
            if abs(d) <= seuil and (best is None or (prio, abs(d)) < (best[2], abs(best[0]))):
                best = (d, v, prio)
    return best


def aimanter_axe(candidats, cibles, seuil: float, pas_grille: float = 0.0) -> tuple[float, list[float]]:
    """(décalage à appliquer, repères visibles) pour un axe. `candidats` : positions de l'élément (bord, milieu, bord) ; `cibles` : [(valeur, priorité)] ;
    `pas_grille` > 0 ajoute la grille (la ligne la plus proche de chaque candidat). Les repères de grille ne sont pas listés : la grille est déjà affichée."""
    toutes = list(cibles)
    if pas_grille > 0:
        toutes += [(multiple_proche(c, pas_grille), GRILLE) for c in candidats]
    r = _meilleur(candidats, toutes, seuil)
    if r is None:
        return 0.0, []
    d = r[0]
    visibles = sorted({v for c in candidats for v, p in cibles if abs(v - (c + d)) < 0.5})
    return d, visibles


def trois(debut: float, taille: float) -> list[float]:
    """Bord, milieu et bord d'un segment."""
    return [debut, debut + taille / 2, debut + taille]
