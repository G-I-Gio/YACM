"""Alignement géométrique (sans interface) : boîtes englobantes d'éléments éventuellement tournés et décalage qui les aligne sur une référence."""
from __future__ import annotations

import math

# Les six alignements : (axe, repère de l'élément et de la référence)
MODES = ("gauche", "centre", "droite", "haut", "milieu", "bas")


def boite(cx: float, cy: float, w: float, h: float, rot: float = 0.0) -> tuple[float, float, float, float]:
    """(x, y, largeur, hauteur) du rectangle qui englobe l'élément une fois tourné de `rot` degrés autour de son centre."""
    a = math.radians(rot or 0.0)
    c, s = abs(math.cos(a)), abs(math.sin(a))
    bw, bh = w * c + h * s, w * s + h * c
    return cx - bw / 2, cy - bh / 2, bw, bh


def decalage(mode: str, boite_elt, boite_ref) -> tuple[float, float]:
    """(dx, dy) à ajouter à la position de l'élément pour qu'il s'aligne sur la référence selon `mode` (l'autre axe ne bouge pas)."""
    x, y, w, h = boite_elt
    rx, ry, rw, rh = boite_ref
    if mode == "gauche":
        return rx - x, 0.0
    if mode == "centre":
        return (rx + rw / 2) - (x + w / 2), 0.0
    if mode == "droite":
        return (rx + rw) - (x + w), 0.0
    if mode == "haut":
        return 0.0, ry - y
    if mode == "milieu":
        return 0.0, (ry + rh / 2) - (y + h / 2)
    if mode == "bas":
        return 0.0, (ry + rh) - (y + h)
    raise ValueError(mode)


def union(boites) -> tuple[float, float, float, float]:
    """Rectangle qui englobe plusieurs boîtes (x, y, largeur, hauteur)."""
    x0, y0 = min(b[0] for b in boites), min(b[1] for b in boites)
    x1, y1 = max(b[0] + b[2] for b in boites), max(b[1] + b[3] for b in boites)
    return x0, y0, x1 - x0, y1 - y0


def repartir(boites, axe: str) -> list[tuple[float, float]]:
    """Décalages (dx, dy), dans l'ordre des `boites`, qui répartissent les éléments à intervalles égaux sur l'axe « horizontal » ou « vertical » :
    le premier et le dernier (selon leur position) ne bougent pas, les autres s'espacent pour que le vide entre deux éléments voisins soit le même.
    Moins de trois éléments : rien ne bouge."""
    n = len(boites)
    sortie = [(0.0, 0.0)] * n
    if n < 3 or axe not in ("horizontal", "vertical"):
        return sortie
    i0, taille = (0, 2) if axe == "horizontal" else (1, 3)
    ordre = sorted(range(n), key=lambda k: boites[k][i0] + boites[k][taille] / 2)
    debut = boites[ordre[0]][i0]
    fin = boites[ordre[-1]][i0] + boites[ordre[-1]][taille]
    vide = (fin - debut - sum(b[taille] for b in boites)) / (n - 1)
    position = debut
    for k in ordre:
        d = position - boites[k][i0]
        sortie[k] = (d, 0.0) if axe == "horizontal" else (0.0, d)
        position += boites[k][taille] + vide
    return sortie


def aligner_bloc(fit, zone, pad, horizontal, vertical, descente):
    """Décale les lignes d'un texte ajusté `fit` = (taille, [[chemin, base]…], capitale, ok), centré par défaut : chaque ligne à gauche / à droite de la zone
    (marge intérieure `pad` comprise), le bloc en haut / en bas. `descente(lignes)` donne la profondeur des jambages. Sans réglage reconnu, rien ne bouge."""
    taille, items, cap, ok = fit
    if horizontal in ("left", "right"):
        for it in items:
            r = it[0].boundingRect()
            it[0].translate((zone.left() + pad[0] - r.left()) if horizontal == "left" else (zone.right() - pad[0] - r.right()), 0)
    if vertical in ("top", "bottom") and items:
        dy = (zone.top() + pad[1] - (items[0][1] - cap)) if vertical == "top" else (zone.bottom() - pad[1] - (items[-1][1] + descente(items)))
        for it in items:
            it[0].translate(0, dy)
            it[1] += dy
    return taille, items, cap, ok


def ep_contour(contour) -> float:
    """Épaisseur (px) du contour d'un texte, 0 sans contour : l'interligne automatique la compte pour que le contour d'une ligne ne recouvre pas la voisine."""
    return float(contour.get("ep", 10) or 0) if contour else 0.0
