"""Règles de la fiche de monstre : texte riche dans la zone du bas ; la zone est raccourcie s'il y a des pièces d'or
(port de `monstre_regles`)."""
from yacm_engine.api import QRectF, draw_placed, item, layout_flow, paint_of, parse_markup, tr


def rendu(c):
    if not c.visible():
        return
    zx, zy, zw, zh0 = c.v("zone")
    zh = zh0
    if c.v("pieces"):
        zh = max(40, min(zh, c.v("bas_pieces") - zy))
    region = QRectF(zx, zy, zw, zh)
    c.rep.items.append(item(c.id, tr("Règles"), "struct", zx + zw / 2, zy + zh0 / 2, zw, zh0, 0, True))
    mask, margin = c.mask()
    fam = c.v("police")
    paras = parse_markup(c.v("texte"), base_b=c.v("regles_gras"), base_i=False)
    if any(paras):
        il = c.v("interligne")
        man = c.v("taille")
        rng = [int(man)] if man else range(int(c.v("taille_max")), int(c.v("taille_min")) - 1, -1)
        res = None
        for px in rng:
            res = layout_flow([{"paras": paras, "px": px, "gap": 0, "family": fam}], fam, region, mask,
                              margin if mask else 0, il, c.v("largeur_min_ligne"), seuils=c.seuils())
            if res.fits:
                break
        c.rep.sizes[c.id] = px
        if not res.fits:
            c.rep.warnings.append(tr("Le texte déborde de sa zone (taille minimale atteinte)"))
        pt = c.v("peinture") or {}
        brush = paint_of(c.v("peinture"), zy, zy + zh)
        for it in res.items:
            draw_placed(c.p, it, fam, brush if pt.get("type") != "couleur" or pt.get("couleur", "#000000").lower() != "#000000" else None)
