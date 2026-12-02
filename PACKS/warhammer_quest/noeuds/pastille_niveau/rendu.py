"""Pastille de niveau : anneau teinté selon le niveau (facultatif) + disque + chiffre (port de `monstre_niveau`).
Le niveau peut porter un « + » (case `plus` : « 4+ ») ; la taille du chiffre diminue si l'encre du texte dépasse `largeur_max` (niveaux à plusieurs chiffres)."""
from yacm_engine.api import QColor, QFontMetricsF, QImage, QPainter, QRectF, families, make_font


def _niveau(c):
    mini, maxi = int(c.v("min")), int(c.v("max"))
    vals = c.card.get("valeurs") or {}
    brut = c.v("niveau")
    if f"{c.id}.niveau" not in vals and f"{c.id}.choix" in vals:        # carte de sort enregistrée avant la pastille dynamique
        brut = vals[f"{c.id}.choix"]
    try:
        n = int(brut)
    except (TypeError, ValueError):
        n = mini
    return max(mini, min(maxi, n))


def rendu(c):
    lvl = _niveau(c)
    if not c.visible():
        return {"niveau": lvl}                              # le niveau reste liable à d'autres nœuds, même caché
    p = c.p
    ring, disc = c.image(c.v("anneau")), c.image(c.v("disque"))
    cs = c.v("couleurs_anneau") or ["#ff0000"]
    x0, y0 = c.v("pos")
    d = float(c.v("diametre") or 100)
    if ring:
        tint = QImage(ring.size(), QImage.Format_ARGB32_Premultiplied)
        tint.fill(QColor(cs[min(lvl, len(cs)) - 1]))
        q = QPainter(tint)
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        q.drawImage(0, 0, ring)
        q.end()
        p.drawImage(QRectF(x0, y0, d, d), tint)
    if disc:
        p.drawImage(QRectF(x0, y0, d, d), disc)
    lib = c.module("liste_monstres")
    texte = f"{lvl}+" if c.v("plus") else str(lvl)
    police, gras = c.v("police"), c.v("gras")
    if police not in families() and c.v("police_secours"):          # police absente de cette machine : repli
        police = c.v("police_secours")
    taille, base, largeur = float(c.v("taille")), float(c.v("base")), float(c.v("largeur_max") or 0)
    px = int(taille)
    while largeur > 0 and px > 18 and QFontMetricsF(make_font(police, px, gras)).tightBoundingRect(texte).width() > largeur:
        px -= 1                                               # largeur de l'encre (et non de la chasse) : le texte reste dans le disque
    base -= (taille - px) * 0.36                              # le chiffre reste centré en hauteur quand il rapetisse
    lib.draw(p, police, px, gras, c.v("cx"), base, texte, QColor(c.v("couleur")), "c")
    return {"niveau": lvl}
