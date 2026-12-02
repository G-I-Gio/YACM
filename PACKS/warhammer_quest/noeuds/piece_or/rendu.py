"""Pièce d'or « VAUT … OR » (Warhammer Quest) : image de pièce + valeur centrée, police de secours si Arial Black manque."""
from yacm_engine.api import QFont, QFontMetricsF, QColor, QPointF, SANS_FALLBACK, families, item, strip_markup, tr


def draw_coin(p, pack, pas, image_rel, x0, y0, value):
    """Pièce dont le coin supérieur gauche est en (x0, y0). Renvoie (largeur, hauteur)."""
    coin = pack.image(image_rel)
    if coin:
        p.drawImage(QPointF(x0, y0), coin)
    cw = coin.width() if coin else 145
    chh = coin.height() if coin else 145
    cx = x0 + cw / 2
    val = strip_markup(value or "").strip()
    pf = pas["police"]
    stretch = 100
    if pf not in families():
        pf = pas["police_secours"]
        stretch = pas["etirement_secours"]

    def pfont(px):
        f = QFont()
        f.setFamilies([pf] + SANS_FALLBACK)
        f.setPixelSize(int(px))
        f.setBold(True)
        f.setStretch(stretch)
        return f

    for label, base_off, size in pas["lignes"]:
        txt = label if label is not None else val
        if not txt:
            continue
        px = size
        w = QFontMetricsF(pfont(px)).horizontalAdvance(txt)
        if label is None:
            while px > 14 and w > pas["largeur_max"]:
                px -= 1
                w = QFontMetricsF(pfont(px)).horizontalAdvance(txt)
        p.setFont(pfont(px))
        p.setPen(QColor("#000000"))
        p.drawText(QPointF(cx - w / 2, y0 + base_off), txt)
    return cw, chh


def rendu(c):
    if not c.visible():
        return
    px0, py0 = c.v("zone")[:2]
    pas = {k: c.v(k) for k in ("police", "police_secours", "etirement_secours", "largeur_max", "lignes")}
    coin = c.image(c.v("image"))
    cw0, ch0 = (coin.width(), coin.height()) if coin else (145, 145)
    with c.tourne(px0 + cw0 / 2, py0 + ch0 / 2):
        cw, chh = draw_coin(c.p, c.pack, pas, c.v("image"), px0, py0, c.v("valeur"))
    c.rep.items.append(item(c.id, tr("Pastille d'or"), "struct", px0 + cw / 2, py0 + chh / 2, cw, chh, c.rotation(), False, True))
