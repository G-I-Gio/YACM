"""Image dessinée à sa taille d'origine à la position `pos` (pleine carte par défaut), ou étirée sur toute la carte avec `pleine_carte`. Un style peut remplacer l'image.
Avec une `zone` [x, y, l, h] (exposée en calque par l'élément), l'image est mise à cette taille, déplaçable, redimensionnable (proportions gardées) et tournante."""
from yacm_engine.api import QRectF, dessiner_image, item, tr


def _dessiner(c, img, rect):
    dessiner_image(c.p, img, rect, c.v("opacite"), c.v("miroir"), c.v("teinte"))


def rendu(c):
    if not c.visible():
        return
    img = c.image(c.v("image"))
    zone = c.v("zone")
    if zone is not None:
        x, y, w, h = zone
        if img:
            with c.tourne(x + w / 2, y + h / 2):
                _dessiner(c, img, QRectF(x, y, w, h))
        c.rep.items.append(item(c.id, tr(c.nom), "struct", x + w / 2, y + h / 2, w, h, c.rotation(), True, True, True))
        return
    if img and c.v("pleine_carte"):                        # calque pleine carte : suit le format de la carte, quelle que soit la taille de l'image
        _dessiner(c, img, QRectF(0, 0, c.W, c.H))
    elif img:
        x, y = c.v("pos") or (0, 0)
        _dessiner(c, img, QRectF(x, y, img.width(), img.height()))
