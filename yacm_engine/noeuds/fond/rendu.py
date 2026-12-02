"""Fond de la carte : une image plein cadre, à défaut une couleur unie."""
from yacm_engine.api import QColor, QRectF


def rendu(c):
    fond = c.v("fond") or {}
    bg = c.image(fond.get("fichier")) if fond.get("type") == "image" else None
    if bg:
        c.p.drawImage(QRectF(0, 0, c.W, c.H), bg)
    else:
        c.p.fillRect(QRectF(0, 0, c.W, c.H), QColor(fond.get("couleur", "#cbbf9f")))
