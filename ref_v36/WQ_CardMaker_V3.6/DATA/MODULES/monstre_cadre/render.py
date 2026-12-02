"""Cadre de la fiche : le bandeau « pour toucher » dépend du nombre de monstres (mono / multi)."""
from wqcards.api import QRectF
from wqcards.monster import monstres_de


def render(c):
    multi = len(monstres_de(c.card, c.data, c.t.get("max_monstres", 2))) > 1
    img = c.image(c.params["cadres"].get("multi" if multi else "mono"))
    if img:
        c.p.drawImage(QRectF(0, 0, c.W, c.H), img)
