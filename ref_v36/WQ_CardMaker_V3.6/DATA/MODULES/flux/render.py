"""Ambiance + règles : deux blocs de texte riche qui coulent dans une même zone et contournent les objets « contour »."""
from wqcards.api import QRectF, draw_placed, item, layout_flow, parse_markup, tr


def render(c):
    P, a = c.params, c.app
    zx, zy, zw, zh = c.zone() or [18, 131, 740, 779]
    if not any(c.visible(k) for k in P.get("etend_si_absents", [])):
        zh += P.get("extension_h", 0)
    region = QRectF(zx, zy, zw, zh)
    show_lore, show_rules = c.visible("lore"), c.visible("regles")
    if show_lore or show_rules:
        c.rep.items.append(item(c.id, tr("Ambiance + Règles"), "struct", region.center().x(), region.center().y(), zw, zh, 0, True))
    mask, margin = c.mask()
    il, ratio = P.get("interligne", 1.04), P.get("ratio_lore", 1.0)
    fonts, sizes = a.get("polices") or {}, a.get("tailles") or {}
    fam_l, fam_r = fonts.get("lore", "Garamond"), fonts.get("regles", "Garamond")
    man_l, man_r = sizes.get("lore"), sizes.get("regles")
    lore_p = parse_markup(c.champ("lore"), base_b=P.get("lore_gras", True), base_i=bool(P.get("lore_italique", True)))
    rule_p = parse_markup(c.champ("regles"), base_b=P.get("regles_gras", True), base_i=False)
    has_lore, has_rules = show_lore and any(lore_p), show_rules and any(rule_p)

    def build(px_l, px_r):
        blocks = []
        if has_lore:
            blocks.append({"paras": lore_p, "px": px_l, "gap": 0, "family": fam_l})
        if has_rules:
            blocks.append({"paras": rule_p, "px": px_r, "gap": P.get("espace_blocs", 8) if has_lore else 0, "family": fam_r})
        return layout_flow(blocks, fam_l, region, mask, margin if mask else 0, il, P.get("largeur_min_ligne", 300.0))

    if has_lore or has_rules:
        if man_l and man_r:
            cand = [(int(man_l), int(man_r))]
        else:
            rng = range(int(P.get("taille_max", 58)), int(P.get("taille_min", 24)) - 1, -1)
            cand = [(int(man_l) if man_l else max(8, round(px * ratio)), int(man_r) if man_r else px) for px in rng]
        result = None
        for pl_, pr_ in cand:
            result = build(pl_, pr_)
            if result.fits:
                break
        c.rep.sizes["lore"], c.rep.sizes["regles"] = pl_, pr_
        if not result.fits:
            c.rep.warnings.append(tr("Le texte déborde de sa zone (taille minimale atteinte)"))
        for it in result.items:
            draw_placed(c.p, it, fam_l)
