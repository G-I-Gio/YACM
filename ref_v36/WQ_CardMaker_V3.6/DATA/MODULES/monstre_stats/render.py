"""Tableau de stats (10 stats fixes), noms des monstres (mode 2 monstres) et jets pour toucher."""
from wqcards.api import paint_of
from wqcards.monster import STATS, LIBELLES_CARTE, _draw, elide, monstres_de, shrink_to


def render(c):
    if not c.visible():
        return
    P, p, a = c.params, c.p, c.app
    mons = monstres_de(c.card, c.data, c.t.get("max_monstres", 2))
    multi = len(mons) > 1
    lay = P["mise_en_page"]["multi" if multi else "mono"]
    fam_s = (a.get("polices") or {}).get(c.id, "Garamond")
    st = P["stats"]
    px_s, bold_s = st.get("taille", 35), st.get("gras", True)
    brush = paint_of((a.get("couleurs") or {}).get(c.id), 100, 400)
    max_w = st.get("largeur_max_valeur", [262, 166])
    cx_names = lay.get("cx_nom", [])
    for k, (key, lib) in enumerate(STATS):
        base = lay["base0"] + k * lay["pas"]
        _draw(p, fam_s, px_s, bold_s, lay["x_libelle"], base, LIBELLES_CARTE[key], brush)
        _draw(p, fam_s, px_s, bold_s, lay["x_deux_points"], base, ":", brush, "r")
        for j, m in enumerate(mons):
            val = str((m.get("stats") or {}).get(key, "")).strip()
            if not val:
                continue
            mw = max_w[min(j, len(max_w) - 1)] if multi else max_w[0]
            px = shrink_to(val, fam_s, px_s, bold_s, mw)
            _draw(p, fam_s, px, bold_s, lay["x_valeur"][j], base, val, brush)
    sm = P.get("petit", {})
    px_sm = sm.get("taille", 29)
    if multi:
        for j, m in enumerate(mons):
            nom = str(m.get("nom", "")).strip().upper()
            if nom:
                nom = elide(nom, fam_s, px_sm, sm.get("gras", True), sm.get("largeur_nom", 177))
                _draw(p, fam_s, px_sm, sm.get("gras", True), cx_names[j], lay["base_nom"], nom, brush, "c")

    # --- jets pour toucher
    ch = P.get("chiffres", {})
    px_n, bold_n, pas_n = ch.get("taille", 38), ch.get("gras", True), ch.get("pas", 50.55)
    lib = P.get("libelles", {})
    rows = lay["bases_toucher"]
    dy_l = lay.get("decalage_libelle", -2)
    xl, al = lay["x_libelle_toucher"], {"center": "c", "right": "r"}.get(lay.get("align_libelle_toucher"), "l")
    _draw(p, fam_s, px_sm, sm.get("gras", True), xl, rows[0] + dy_l, lib.get("cc", "CC ADVERSE"), brush, al)
    for col in range(10):
        _draw(p, fam_s, px_n, bold_n, lay["x_case0"] + col * pas_n, rows[0], str(col + 1), brush, "c")
    for j, m in enumerate(mons):
        base = rows[1 + j]
        label = lib.get("toucher", "POUR TOUCHER") if not multi else elide(
            str(m.get("nom", "")).strip().upper(), fam_s, px_sm, sm.get("gras", True), sm.get("largeur_nom", 177))
        _draw(p, fam_s, px_sm, sm.get("gras", True), xl, base + dy_l, label, brush, al)
        for col, v in enumerate(c.data.monster_toucher(m)):
            _draw(p, fam_s, px_n, bold_n, lay["x_case0"] + col * pas_n, base, v, brush, "c")
