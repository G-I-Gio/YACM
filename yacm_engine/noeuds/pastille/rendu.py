"""Pastille générique : un fond (image) et un texte posé dessus, centré, qui rapetisse pour tenir. Sortie `texte` (liable à d'autres nœuds).
Sans image de fond, la zone du texte est un carré de `diametre` ; `part_texte` est la part du fond que le texte peut occuper."""
from yacm_engine.api import QRectF, draw_fit_text, item, tr

CFG = ("taille_max", "taille_min", "interligne", "interligne_auto", "espace_lignes", "pad", "gras", "italique", "souligne", "sans_accents", "deux_lignes_auto", "gain_deux_lignes")


def rendu(c):
    texte = str(c.v("valeur") if c.v("valeur") is not None else "")
    sortie = {"texte": texte}
    if not c.visible():
        return sortie
    img = c.image(c.v("fond"))
    zone = c.v("zone")
    if zone is not None:                                   # élément déplaçable, redimensionnable et tournant
        x, y, w, h = zone
    else:
        x, y = c.v("pos") or (0, 0)
        w, h = (float(img.width()), float(img.height())) if img else (float(c.v("diametre") or 100),) * 2
    rot = c.rotation() if zone is not None else 0
    if img:
        with c.tourne(x + w / 2, y + h / 2):
            c.p.drawImage(QRectF(x, y, w, h), img)
    part = float(c.v("part_texte") or 0.7)
    zt = [x + w * (1 - part) / 2, y + h * (1 - part) / 2, w * part, h * part]
    if texte.strip():
        cfg = {k: c.v(k) for k in CFG}
        draw_fit_text(c.p, c.rep, c.id, texte, zt, cfg, c.v("police"), c.v("taille"), c.v("peinture"), tr(c.nom), c.v("contour"), rot)
    if zone is not None:
        c.rep.items = [i for i in c.rep.items if i["key"] != c.id]          # le texte ne se déplace pas seul : c'est la pastille entière
        c.rep.items.append(item(c.id, tr(c.nom), "struct", x + w / 2, y + h / 2, w, h, rot, True, True, True))
    return sortie
