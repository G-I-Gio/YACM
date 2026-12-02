"""Tableau de stats (libellé : valeur), noms des monstres (mode 2 monstres) et jets pour toucher (port du module V3 `monstre_stats`)."""
from yacm_engine.api import paint_of


def rendu(c):
    if not c.visible():
        return
    lib = c.module("liste_monstres")
    p = c.p
    mons = c.v("liste") or []
    multi = len(mons) > 1
    lay = c.v("mise_en_page")["multi" if multi else "mono"]
    fam = c.v("police")
    st = c.v("stats_style")
    px_s, bold_s = st.get("taille", 35), st.get("gras", True)
    brush = paint_of(c.v("peinture"), 100, 400)
    max_w = st.get("largeur_max_valeur", [262, 166])
    cx_names = lay.get("cx_nom", [])
    stats = c.v("stats")
    for k, (key, libelle) in enumerate(stats):
        base = lay["base0"] + k * lay["pas"]
        lib.draw(p, fam, px_s, bold_s, lay["x_libelle"], base, libelle, brush)
        lib.draw(p, fam, px_s, bold_s, lay["x_deux_points"], base, ":", brush, "r")
        for j, m in enumerate(mons):
            val = str((m.get("stats") or {}).get(key, "")).strip()
            if not val:
                continue
            mw = max_w[min(j, len(max_w) - 1)] if multi else max_w[0]
            px = lib.shrink_to(val, fam, px_s, bold_s, mw)
            lib.draw(p, fam, px, bold_s, lay["x_valeur"][j], base, val, brush)
    sm = c.v("petit")
    px_sm = sm.get("taille", 29)
    if multi:
        for j, m in enumerate(mons):
            nom = str(m.get("nom", "")).strip().upper()
            if nom:
                nom = lib.elide(nom, fam, px_sm, sm.get("gras", True), sm.get("largeur_nom", 177))
                lib.draw(p, fam, px_sm, sm.get("gras", True), cx_names[j], lay["base_nom"], nom, brush, "c")

    # --- jets pour toucher
    ch = c.v("chiffres")
    px_n, bold_n, pas_n = ch.get("taille", 38), ch.get("gras", True), ch.get("pas", 50.55)
    libs = c.v("libelles")
    rows = lay["bases_toucher"]
    dy_l = lay.get("decalage_libelle", -2)
    xl, al = lay["x_libelle_toucher"], {"center": "c", "right": "r"}.get(lay.get("align_libelle_toucher"), "l")
    lib.draw(p, fam, px_sm, sm.get("gras", True), xl, rows[0] + dy_l, libs.get("cc", "CC ADVERSE"), brush, al)
    for col in range(10):
        lib.draw(p, fam, px_n, bold_n, lay["x_case0"] + col * pas_n, rows[0], str(col + 1), brush, "c")
    table = c.table(c.v("table_jets"))
    for j, m in enumerate(mons):
        base = rows[1 + j]
        label = libs.get("toucher", "POUR TOUCHER") if not multi else lib.elide(
            str(m.get("nom", "")).strip().upper(), fam, px_sm, sm.get("gras", True), sm.get("largeur_nom", 177))
        lib.draw(p, fam, px_sm, sm.get("gras", True), xl, base + dy_l, label, brush, al)
        for col, v in enumerate(lib.toucher_de(table, m)):
            lib.draw(p, fam, px_n, bold_n, lay["x_case0"] + col * pas_n, base, v, brush, "c")
