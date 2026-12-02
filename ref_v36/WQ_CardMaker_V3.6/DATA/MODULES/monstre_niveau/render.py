"""Pastille de niveau : anneau teinté selon le niveau + disque blanc + chiffre (recouvre le « M » du cadre)."""
from wqcards.api import QColor, QImage, QPainter, QRectF
from wqcards.monster import _draw


def render(c):
    nv = c.params
    if not nv or not c.visible():
        return
    p = c.p
    mini, maxi = int(nv.get("min", 1)), int(nv.get("max", 10))
    lvl = max(mini, min(maxi, int(c.champ("niveau", mini))))
    ring, disc = c.image(nv.get("anneau")), c.image(nv.get("disque"))
    cs = nv.get("couleurs_anneau") or ["#ff0000"]
    x0, y0 = nv["pos"]
    if ring:
        tint = QImage(ring.size(), QImage.Format_ARGB32_Premultiplied)
        tint.fill(QColor(cs[min(lvl, len(cs)) - 1]))
        q = QPainter(tint)
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        q.drawImage(0, 0, ring)
        q.end()
        p.drawImage(QRectF(x0, y0, 100, 100), tint)
    if disc:
        p.drawImage(QRectF(x0, y0, 100, 100), disc)
    _draw(p, "Garamond", nv.get("taille", 60), nv.get("gras", True), nv["cx"], nv["base"], str(lvl),
          QColor(nv.get("couleur", "#000000")), "c")
