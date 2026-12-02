"""Image dessinée à sa taille d'origine à la position `pos` (pleine carte par défaut). Un style peut remplacer l'image.
Avec une `zone` [x, y, l, h] (exposée en calque par l'élément), l'image est mise à cette taille, déplaçable, redimensionnable (proportions gardées) et tournante."""
from yacm_engine.api import QRectF, item, tr


def rendu(c):
    if not c.visible():
        return
    img = c.image(c.v("image"))
    zone = c.v("zone")
    if zone is not None:
        x, y, w, h = zone
        if img:
            with c.tourne(x + w / 2, y + h / 2):
                c.p.drawImage(QRectF(x, y, w, h), img)
        c.rep.items.append(item(c.id, tr(c.nom), "struct", x + w / 2, y + h / 2, w, h, c.rotation(), True, True, True))
        return
    if img:
        x, y = c.v("pos") or (0, 0)
        c.p.drawImage(QRectF(x, y, img.width(), img.height()), img)
