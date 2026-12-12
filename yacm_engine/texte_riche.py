"""Mots d'un texte riche (placés par `layout_flow`) dessinés avec une couleur ou un dégradé et un contour : une seule peinture pour toute la zone."""
from __future__ import annotations

from PySide6.QtGui import QPainterPath

from .draw import draw_outline, draw_placed, make_font, paint_of


def dessiner_mots(p, places, peinture, y0: float, y1: float, contour=None) -> None:
    """`places` : [(mot placé, famille)]. Sans peinture ni contour, rien ne change (texte noir). Le dégradé s'étend de y0 (haut de la zone) à y1 (bas).
    Tous les contours sont tracés avant tous les remplissages : le contour d'un mot ne recouvre jamais les lettres du voisin."""
    if contour and float(contour.get("ep", 0) or 0) > 0:
        for it, fam in places:
            chemin = QPainterPath()
            chemin.addText(it.x, it.y, make_font(it.family or fam, it.px, it.bold, it.italic), it.text)
            draw_outline(p, chemin, y1, y1 - y0, peinture, contour)
    pinceau = paint_of(peinture, y0, y1) if peinture else None
    for it, fam in places:
        draw_placed(p, it, fam, brush=pinceau)
