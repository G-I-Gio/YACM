"""Traits de coupe prolongés jusqu'aux bords de la feuille : chaque ligne de coupe d'une carte continue dans la marge, pour guider la règle ou le massicot."""
from __future__ import annotations

from PySide6.QtGui import QColor, QPainter

POUCE_MM = 25.4
ECART_MM = 0.3          # espace laissé entre le fond perdu de la carte et le début du trait
EPAISSEUR_MM = 0.15


def positions_cartes(pg: dict, g: dict, plan_carte: dict, calage_mm=(0.0, 0.0)) -> list[tuple[int, int, float, float]]:
    """(ligne, colonne, x, y) en mm du coin haut-gauche (fond perdu compris) de chaque carte d'une page ; le verso suit le calage."""
    tw, th = plan_carte["total_mm"]
    out = []
    for _, case in pg["cases"]:
        r, c = divmod(case, g["colonnes"])
        x, y = g["origine_mm"][0] + c * tw, g["origine_mm"][1] + r * th
        if pg["cote"] == "verso":
            x, y = x + calage_mm[0], y + calage_mm[1]
        out.append((r, c, x, y))
    return out


def _vertical(p, px, ep, xc, ya, yb):
    """Trait vertical (mm), aligné sur les pixels : un trait fin ne doit être ni lissé ni perdu à l'arrondi."""
    y0, y1 = round(ya * px), round(yb * px)
    if y1 > y0:
        p.fillRect(round(xc * px - ep / 2), y0, ep, y1 - y0, QColor("#000000"))


def _horizontal(p, px, ep, yc, xa, xb):
    x0, x1 = round(xa * px), round(xb * px)
    if x1 > x0:
        p.fillRect(x0, round(yc * px - ep / 2), x1 - x0, ep, QColor("#000000"))


def _colonnes(p, cartes, px, ep, dim, fond, ph):
    """Chaque colonne : ses deux lignes de coupe verticales, du bord haut de la page à la première carte et de la dernière carte au bord bas."""
    for c in {c for _, c, _, _ in cartes}:
        col = [(x, y) for _, cc, x, y in cartes if cc == c]
        haut, bas, x = min(y for _, y in col), max(y for _, y in col) + dim[1], col[0][0]
        for xc in (x + fond[0], x + dim[0] - fond[0]):
            _vertical(p, px, ep, xc, 0, haut - ECART_MM)
            _vertical(p, px, ep, xc, bas + ECART_MM, ph)


def _lignes(p, cartes, px, ep, dim, fond, pw):
    """Chaque ligne : ses deux lignes de coupe horizontales, du bord gauche de la page à la première carte et de la dernière carte au bord droit."""
    for r in {r for r, _, _, _ in cartes}:
        lig = [(x, y) for rr, _, x, y in cartes if rr == r]
        gauche, droite, y = min(x for x, _ in lig), max(x for x, _ in lig) + dim[0], lig[0][1]
        for yc in (y + fond[1], y + dim[1] - fond[1]):
            _horizontal(p, px, ep, yc, 0, gauche - ECART_MM)
            _horizontal(p, px, ep, yc, droite + ECART_MM, pw)


def prolonger_traits(p: QPainter, pg: dict, g: dict, plan_carte: dict, calage_mm=(0.0, 0.0), reperes: bool = True, faces: str = "les_deux") -> None:
    """Si `plan_carte["prolonger"]` et que cette face reçoit des repères (`reperes`, `faces` : verso, recto ou les_deux), dessine de part et d'autre de la grille
    la suite de chaque ligne de coupe jusqu'au bord de la page (colonnes vers le haut et le bas, lignes vers la gauche et la droite). Sans effet sur les feuilles à plier."""
    if not (reperes and faces in ("les_deux", pg["cote"]) and plan_carte.get("prolonger")) or pg["cote"] == "plie":
        return
    px = plan_carte["dpi"] / POUCE_MM
    fond = (plan_carte["fond"][0] / plan_carte["ppm"][0], plan_carte["fond"][1] / plan_carte["ppm"][1])
    ep = max(1, round(EPAISSEUR_MM * px))
    cartes = positions_cartes(pg, g, plan_carte, calage_mm)
    _colonnes(p, cartes, px, ep, plan_carte["total_mm"], fond, g["page_mm"][1])
    _lignes(p, cartes, px, ep, plan_carte["total_mm"], fond, g["page_mm"][0])
