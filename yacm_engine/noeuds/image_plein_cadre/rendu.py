"""Image tracée sur toute la carte (bandeaux, bordures, cadres) quand l'élément est visible, avec teinte, opacité et miroir facultatifs.
La teinte remplace la couleur dominante de l'image par la couleur choisie (voir `teinte_image`)."""
from yacm_engine.api import QRectF, dessiner_image


def rendu(c):
    if not c.visible():
        return
    img = c.image(c.v("image"))
    if img:
        dessiner_image(c.p, img, QRectF(0, 0, c.W, c.H), c.v("opacite"), c.v("miroir"), c.v("teinte"))
