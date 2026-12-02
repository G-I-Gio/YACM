"""Une liste de valeurs (par exemple la ligne d'une table) écrite en rang dans une zone : chaque valeur est centrée dans sa case (zone divisée en parts égales),
toutes à la même taille (la taille choisie, sinon `taille_max`)."""
from yacm_engine.api import draw_fit_text, item, tr


def rendu(c):
    zone = c.v("zone")
    if zone is None or not c.visible():
        return
    vals = [str(v) for v in (c.v("valeurs") or [])]
    x, y, w, h = zone
    if vals:
        px = c.v("taille") or c.v("taille_max") or 40
        cfg = {"taille_max": px, "taille_min": 4, "interligne": c.v("interligne"), "pad": [2, 2], "gras": c.v("gras"), "italique": c.v("italique")}
        case = w / len(vals)
        for i, v in enumerate(vals):
            if v.strip():
                draw_fit_text(c.p, c.rep, c.id, v, [x + i * case, y, case, h], cfg, c.v("police"), px, c.v("peinture"), tr(c.nom), c.v("contour"), None)
    c.rep.items = [i for i in c.rep.items if i["key"] != c.id]          # une seule poignée pour toute la rangée
    c.rep.items.append(item(c.id, tr(c.nom), "struct", x + w / 2, y + h / 2, w, h, 0.0, True, False))
