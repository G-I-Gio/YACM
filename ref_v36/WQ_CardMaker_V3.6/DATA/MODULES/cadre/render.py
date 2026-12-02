"""Image plein cadre (bandeaux, bordures) tracée au-dessus du fond. « oui » : image de l'apparence, à défaut celle du type."""
from wqcards.api import QRectF


def render(c):
    if not c.visible():
        return
    defaut = (c.t.get("apparence_defaut") or {}).get("bordures")
    img = c.image(c.app.get("bordures") or c.params.get("image") or defaut)
    if img:
        c.p.drawImage(QRectF(0, 0, c.W, c.H), img)
