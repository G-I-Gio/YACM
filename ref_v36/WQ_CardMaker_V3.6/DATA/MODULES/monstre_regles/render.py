"""Règles de la fiche de monstre : texte riche dans la zone du bas ; la zone est raccourcie s'il y a des pièces d'or."""
from wqcards.api import QRectF, draw_placed, item, layout_flow, paint_of, parse_markup, tr


def render(c):
    if not c.visible():
        return
    fl, a = c.params, c.app
    zx, zy, zw, zh = c.zone()
    if c.shared.get("pieces"):
        zh = max(40, min(zh, fl.get("bas_pieces", 984) - zy))
    region = QRectF(zx, zy, zw, zh)
    c.rep.items.append(item(c.id, tr("Règles"), "struct", zx + zw / 2, c.zone()[1] + c.zone()[3] / 2, zw, c.zone()[3], 0, True))
    mask, margin = c.mask()
    fam_r = (a.get("polices") or {}).get(c.id, "Garamond")
    cols = a.get("couleurs") or {}
    paras = parse_markup(c.champ("texte"), base_b=fl.get("regles_gras", True), base_i=False)
    if any(paras):
        il = fl.get("interligne", 0.96)
        man = (a.get("tailles") or {}).get(c.id)
        rng = [int(man)] if man else range(int(fl.get("taille_max", 50)), int(fl.get("taille_min", 24)) - 1, -1)
        res = None
        for px in rng:
            res = layout_flow([{"paras": paras, "px": px, "gap": 0, "family": fam_r}], fam_r, region, mask,
                              margin if mask else 0, il, fl.get("largeur_min_ligne", 300.0))
            if res.fits:
                break
        c.rep.sizes[c.id] = px
        if not res.fits:
            c.rep.warnings.append(tr("Le texte déborde de sa zone (taille minimale atteinte)"))
        brush_r = paint_of(cols.get(c.id), zy, zy + zh)
        pc = cols.get(c.id, {})
        for it in res.items:
            draw_placed(c.p, it, fam_r, brush_r if pc.get("type") != "couleur" or pc.get("couleur", "#000000").lower() != "#000000" else None)
