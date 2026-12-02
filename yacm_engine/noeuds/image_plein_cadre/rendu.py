"""Image tracée sur toute la carte (bandeaux, bordures) quand l'élément est visible, avec une teinte facultative.

Teinte : la couleur dominante de l'image est remplacée par la couleur choisie ; le reste (lettres noires, médaillons transparents)
garde son aspect. Une image presque noire est simplement remplie de la couleur choisie (son canal alpha est conservé)."""
from yacm_engine.api import QColor, QImage, QPainter, QRectF

_CACHE: dict = {}


def _dominante(img: QImage):
    """Couleur (r, g, b) la plus fréquente parmi les pixels opaques (échantillon d'un pixel sur 8)."""
    comptes: dict = {}
    for y in range(0, img.height(), 8):
        for x in range(0, img.width(), 8):
            c = img.pixelColor(x, y)
            if c.alpha() >= 250:
                k = (c.red(), c.green(), c.blue())
                comptes[k] = comptes.get(k, 0) + 1
    return max(comptes, key=comptes.get) if comptes else None


def _separer(src: QImage):
    """(cadre, lettres) : le cadre est l'ensemble des pixels non transparents reliés au bord de l'image ; le reste (lettres au centre
    des médaillons) forme les « lettres ». Deux images ARGB32 de même taille."""
    w, h = src.width(), src.height()
    buf = bytearray(src.constBits())
    alpha = buf[3::4]
    vu = bytearray(w * h)
    pile = [i for i in range(w) if alpha[i]] + [(h - 1) * w + i for i in range(w) if alpha[(h - 1) * w + i]]
    pile += [j * w + k for j in range(h) for k in (0, w - 1) if alpha[j * w + k]]
    for i in pile:
        vu[i] = 1
    while pile:
        i = pile.pop()
        x = i % w
        for j in ((i - 1) if x else -1, (i + 1) if x < w - 1 else -1, i - w, i + w):
            if 0 <= j < w * h and alpha[j] and not vu[j]:
                vu[j] = 1
                pile.append(j)
    bande, lettres = bytearray(buf), bytearray(buf)
    a_bande = bytearray(alpha)
    a_lettres = bytearray(alpha)
    for i in range(w * h):
        if vu[i]:
            a_lettres[i] = 0
        else:
            a_bande[i] = 0
    bande[3::4], lettres[3::4] = a_bande, a_lettres
    return (QImage(bytes(bande), w, h, src.bytesPerLine(), QImage.Format_ARGB32).copy(),
            QImage(bytes(lettres), w, h, src.bytesPerLine(), QImage.Format_ARGB32).copy())


def _teintee(img: QImage, couleur: QColor) -> QImage:
    cle = (img.cacheKey(), couleur.rgb())
    res = _CACHE.get(cle)
    if res is not None:
        return res
    dom = _dominante(img)
    src = img.convertToFormat(QImage.Format_ARGB32)
    if dom is None or sum(dom) < 72:                       # image sombre : le cadre (relié au bord de l'image) est rempli de la couleur, les lettres isolées gardent la leur
        bande, lettres = _separer(src)
        res = QImage(bande.size(), QImage.Format_ARGB32_Premultiplied)
        res.fill(couleur)
        q = QPainter(res)
        q.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        q.drawImage(0, 0, bande)
        q.setCompositionMode(QPainter.CompositionMode_SourceOver)
        q.drawImage(0, 0, lettres)
        q.end()
    else:                                                  # gain par canal : la couleur dominante devient la couleur choisie, le noir reste noir
        buf = bytearray(src.constBits())                   # BGRA, alpha non prémultiplié
        cible = (couleur.red(), couleur.green(), couleur.blue())
        for canal, (c, d) in zip((2, 1, 0), zip(cible, dom)):
            g = c / d if d else 1.0
            buf[canal::4] = buf[canal::4].translate(bytes(min(255, int(round(v * g))) for v in range(256)))
        res = QImage(bytes(buf), src.width(), src.height(), src.bytesPerLine(), QImage.Format_ARGB32).copy()
    if len(_CACHE) >= 8:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[cle] = res
    return res


def _couleur(peinture):
    if not peinture:
        return None
    if peinture.get("type") == "degrade":
        st = peinture.get("stops") or []
        return QColor(st[0]["couleur"]) if st else None
    return QColor(peinture.get("couleur", "#000000"))


def rendu(c):
    if not c.visible():
        return
    img = c.image(c.v("image"))
    if img:
        col = _couleur(c.v("teinte"))
        if col is not None and col.isValid():
            img = _teintee(img, col)
        c.p.drawImage(QRectF(0, 0, c.W, c.H), img)
