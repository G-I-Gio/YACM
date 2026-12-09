"""Pièce d'or « VAUT … OR » (Warhammer Quest) : image de pièce + valeur centrée, police de secours si Arial Black manque.

Le texte reprend le gabarit d'origine (calques « valeur d'or » des XCF) : Arial Black sans gras artificiel, interlettrage serré, et un palier de taille et de
position selon la longueur de la valeur (`paliers`). Sans palier, l'ancienne mise en page (`lignes`, valeur réduite jusqu'à `largeur_max`) s'applique."""
from yacm_engine.api import QFont, QFontMetricsF, QColor, QPointF, SANS_FALLBACK, families, item, strip_markup, tr


def palier(paliers, n):
    """Le palier [max_caractères, taille_valeur, interlettrage, base_VAUT, base_valeur, base_OR] qui convient à une valeur de `n` caractères (le dernier au-delà)."""
    return next((p for p in paliers if n <= p[0]), paliers[-1])


def lignes_du_palier(pas, val):
    """(lignes [(texte|None, base, taille)], interlettrage) : les libellés de `lignes` gardent leur taille, le palier fixe la valeur, les positions et l'interlettrage."""
    _, taille, espacement, b_haut, b_val, b_bas = palier(pas["paliers"], len(val))
    haut, _, bas = pas["lignes"]
    return [(haut[0], b_haut, haut[2]), (None, b_val, taille), (bas[0], b_bas, bas[2])], espacement


def draw_coin(p, pack, pas, image_rel, x0, y0, value):
    """Pièce dont le coin supérieur gauche est en (x0, y0). Renvoie (largeur, hauteur)."""
    coin = pack.image(image_rel)
    if coin:
        p.drawImage(QPointF(x0, y0), coin)
    cw = coin.width() if coin else 145
    chh = coin.height() if coin else 145
    val = strip_markup(value or "").strip()
    pf = pas["police"]
    stretch, gras = 100, False
    if pf not in families():
        pf, stretch, gras = pas["police_secours"], pas["etirement_secours"], True
    if pas.get("paliers"):
        lignes, espacement = lignes_du_palier(pas, val)
        cx = x0 + (cw - 1) / 2                                                   # le centre du calque d'origine (144 px de large) tombe à 72 px
    else:
        lignes, espacement, gras, cx = pas["lignes"], 0, True, x0 + cw / 2       # ancienne mise en page

    def pfont(px):
        f = QFont()
        f.setFamilies([pf] + SANS_FALLBACK)
        f.setPixelSize(int(px))
        f.setBold(gras)
        f.setStretch(stretch)
        f.setLetterSpacing(QFont.AbsoluteSpacing, espacement)
        return f

    for label, base_off, size in lignes:
        txt = label if label is not None else val
        if not txt:
            continue
        px = size
        w = QFontMetricsF(pfont(px)).horizontalAdvance(txt)
        if label is None:
            while px > 14 and w - espacement > pas["largeur_max"]:
                px -= 1
                w = QFontMetricsF(pfont(px)).horizontalAdvance(txt)
        p.setFont(pfont(px))
        p.setPen(QColor("#000000"))
        p.drawText(QPointF(cx - (w - espacement) / 2, y0 + base_off), txt)         # centré sur l'encre : l'interlettrage s'ajoute aussi après la dernière lettre
    return cw, chh


def rendu(c):
    if not c.visible():
        return
    px0, py0 = c.v("zone")[:2]
    pas = {k: c.v(k) for k in ("police", "police_secours", "etirement_secours", "largeur_max", "lignes", "paliers")}
    coin = c.image(c.v("image"))
    cw0, ch0 = (coin.width(), coin.height()) if coin else (145, 145)
    with c.tourne(px0 + cw0 / 2, py0 + ch0 / 2):
        cw, chh = draw_coin(c.p, c.pack, pas, c.v("image"), px0, py0, c.v("valeur"))
    c.rep.items.append(item(c.id, tr("Pastille d'or"), "struct", px0 + cw / 2, py0 + chh / 2, cw, chh, c.rotation(), False, True))
