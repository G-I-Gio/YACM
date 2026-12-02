"""Image dessinée telle quelle (pleine carte par défaut). Le style peut la remplacer : apparence.<id> = chemin de l'image."""
from wqcards.api import QRectF


def render(c):
    if not c.visible():
        return
    img = c.image(c.app.get(c.id) or c.params.get("image"))
    if img:
        x, y = c.params.get("pos") or (0, 0)
        c.p.drawImage(QRectF(x, y, img.width(), img.height()), img)
