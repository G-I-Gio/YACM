"""Rectangle peint : couleur ou dégradé (vertical, horizontal ou en diagonale), angles arrondis, bordure. Sans arrondi ni bordure, le dessin est celui d'un simple rectangle plein."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QLinearGradient, QPainter, QPen

from .draw import paint_of

SENS = ("vertical", "horizontal", "diagonale")


def pinceau_rect(peinture, x: float, y: float, w: float, h: float, sens: str = "vertical"):
    """Peinture du rectangle : une couleur, ou un dégradé orienté (haut → bas, gauche → droite, ou coin haut-gauche → coin bas-droit)."""
    if not peinture or peinture.get("type") != "degrade" or sens not in ("horizontal", "diagonale"):
        return paint_of(peinture, y, y + h)
    g = QLinearGradient(QPointF(x, y), QPointF(x + w, y if sens == "horizontal" else y + h))
    for st in peinture.get("stops", []):
        g.setColorAt(max(0.0, min(1.0, st["pos"])), paint_of({"type": "couleur", "couleur": st["couleur"]}, 0, 1))
    return g


def _nombre(v, defaut: float = 0.0) -> float:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return defaut
    return v if v == v else defaut


def dessiner_rect(p: QPainter, rect, peinture, sens=None, rayon=0.0, bordure=None) -> None:
    """Remplit le rectangle `rect` = (x, y, w, h) ; `rayon` : arrondi des angles (px) ; `bordure` : {"ep": px, "peinture": couleur | dégradé | {"type": "texte"} = celle du remplissage},
    tracée à l'intérieur du rectangle (sa taille ne change pas)."""
    x, y, w, h = rect
    rayon = max(0.0, min(_nombre(rayon), min(w, h) / 2))
    ep = max(0.0, min(_nombre((bordure or {}).get("ep")), min(w, h) / 2)) if isinstance(bordure, dict) else 0.0
    sens = sens if sens in SENS else "vertical"
    fond = pinceau_rect(peinture, x, y, w, h, sens)
    if rayon <= 0 and ep <= 0:
        p.fillRect(QRectF(x, y, w, h), QBrush(fond))      # QBrush explicite : un dégradé passé tel quel est lu comme une couleur unie
        return
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(fond)
    p.drawRoundedRect(QRectF(x, y, w, h), rayon, rayon)
    if ep > 0:
        pe = bordure.get("peinture") or {"type": "couleur", "couleur": "#000000"}
        pe = peinture if pe.get("type") == "texte" else pe
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QBrush(pinceau_rect(pe, x, y, w, h, sens)), ep, Qt.SolidLine, Qt.FlatCap, Qt.RoundJoin))
        p.drawRoundedRect(QRectF(x + ep / 2, y + ep / 2, w - ep, h - ep), max(0.0, rayon - ep / 2), max(0.0, rayon - ep / 2))
    p.restore()
