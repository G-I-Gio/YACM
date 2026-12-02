"""Moteur de rendu unique : sert à l'aperçu ET à l'export PNG (donc WYSIWYG)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from .i18n import N_, tr

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen, QTransform)

# --------------------------------------------------------------------------- polices
_font_cache: dict[tuple, QFont] = {}
_adv_cache: dict[tuple, float] = {}
FAKE_BOLD_DIV = 30.0
FAKE_BOLD_MODE = "smear"     # 'smear' = épaississement horizontal (rendu GIMP/Windows), 'stroke' = contour
FAKE_BOLD_X = 24.0           # décalage = taille / FAKE_BOLD_X
FAKE_BOLD_Y = 1 / 60
SANS_FALLBACK = ["Arial", "Liberation Sans", "Helvetica", "DejaVu Sans"]


_faces: dict[tuple, tuple] = {}
_fam_cache: list = []


def _families():
    if not _fam_cache:
        _fam_cache.append(set(QFontDatabase.families()))
    return _fam_cache[0]


def face(family: str, bold: bool, italic: bool):
    """(gras_réel, italique_réel, gras_synthétique) : la famille Garamond n'a pas de gras-italique,
    on prend l'italique et on épaissit le tracé nous-mêmes (rendu identique sur toutes les machines)."""
    key = (family, bold, italic)
    r = _faces.get(key)
    if r is None:
        r = (bold, italic, False)
        if bold and italic and family.lower() not in ("arial", "sans"):
            styles = [x.lower() for x in QFontDatabase.styles(family)]
            if not any("bold" in x and ("italic" in x or "oblique" in x) for x in styles):
                r = (False, True, True)
        _faces[key] = r
    return r


def make_font(family: str, px: int, bold=False, italic=False) -> QFont:
    bold, italic, _ = face(family, bold, italic)
    key = (family, px, bold, italic)
    f = _font_cache.get(key)
    if f is None:
        f = QFont()
        if family.lower() in ("arial", "sans"):
            f.setFamilies(SANS_FALLBACK)
        else:
            f.setFamily(family)
        f.setPixelSize(max(1, int(px)))
        f.setBold(bold)
        f.setItalic(italic)
        f.setStyleStrategy(QFont.PreferAntialias)
        f.setHintingPreference(QFont.PreferNoHinting)
        _font_cache[key] = f
    return f


def advance(family, px, bold, italic, text) -> float:
    bold, italic, _ = face(family, bold, italic)
    key = (family, px, bold, italic, text)
    v = _adv_cache.get(key)
    if v is None:
        v = QFontMetricsF(make_font(family, px, bold, italic)).horizontalAdvance(text)
        if len(_adv_cache) > 50000:
            _adv_cache.clear()
        _adv_cache[key] = v
    return v


# --------------------------------------------------------------------------- balisage <b> <i>
_TAG = re.compile(r"(</?[biu]>)")


def parse_markup(src: str, base_b=False, base_i=False):
    """'abc <b>gras</b> <i>x</i> <u>souligné</u>\\nligne2' -> [[(texte, gras, italique, souligné), ...], ...] (1 liste par paragraphe).
    <b> et <i> inversent le style de base du bloc ; <u> souligne."""
    paras = [[]]
    b = i = u = False
    for part in _TAG.split(src or ""):
        if part == "<b>":
            b = True
        elif part == "</b>":
            b = False
        elif part == "<i>":
            i = True
        elif part == "</i>":
            i = False
        elif part == "<u>":
            u = True
        elif part == "</u>":
            u = False
        elif part:
            part = part.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
            chunks = part.split("\n")
            for n, chunk in enumerate(chunks):
                if n > 0:
                    paras.append([])
                if chunk:
                    paras[-1].append((chunk, base_b != b, base_i != i, u))
    return paras


def strip_markup(src: str) -> str:
    return _TAG.sub("", src or "").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")


# --------------------------------------------------------------------------- masque de contournement
_THRESH = bytes(1 if v >= 40 else 0 for v in range(256))


class ArtMask:
    """Silhouette de l'illustration (une plage x par ligne de pixels) pour y faire contourner le texte."""

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.rows: list[tuple[int, int] | None] = [None] * h

    @classmethod
    def build(cls, w, h, art: QImage, cx, cy, scale):
        return cls.from_paint(w, h, lambda p: (p.translate(cx, cy), p.scale(scale, scale),
                                               p.drawImage(QPointF(-art.width() / 2, -art.height() / 2), art)))

    @classmethod
    def from_paint(cls, w, h, fn):
        """Silhouette dessinée par fn(painter) sur un calque Alpha8 (images, rectangles de texte, rotations…)."""
        m = cls(w, h)
        img = QImage(w, h, QImage.Format_Alpha8)
        img.fill(0)
        p = QPainter(img)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        fn(p)
        p.end()
        bpl = img.bytesPerLine()
        buf = bytes(img.constBits())
        for y in range(h):
            row = buf[y * bpl:y * bpl + w].translate(_THRESH)
            a = row.find(1)
            if a >= 0:
                m.rows[y] = (a, row.rfind(1) + 1)
        return m

    def extent(self, y0: float, y1: float, margin: float):
        lo = max(0, int(y0 - margin))
        hi = min(self.h - 1, int(y1 + margin))
        mn, mx = None, None
        for y in range(lo, hi + 1):
            r = self.rows[y]
            if r:
                if mn is None or r[0] < mn:
                    mn = r[0]
                if mx is None or r[1] > mx:
                    mx = r[1]
        return mn, mx

    def bbox(self):
        ys = [y for y, r in enumerate(self.rows) if r]
        if not ys:
            return None
        xs0 = min(self.rows[y][0] for y in ys)
        xs1 = max(self.rows[y][1] for y in ys)
        return QRectF(xs0, ys[0], xs1 - xs0, ys[-1] - ys[0] + 1)


# --------------------------------------------------------------------------- texte en flux
@dataclass
class Placed:
    text: str
    x: float
    y: float          # ligne de base
    px: int
    bold: bool
    italic: bool
    family: str = ""
    u: bool = False


@dataclass
class FlowResult:
    items: list = field(default_factory=list)
    bottom: float = 0.0
    fits: bool = True
    max_right: float = 0.0


def _words(para, family, px, space_px):
    """Découpe un paragraphe en mots insécables : ([(texte,gras,italique)...], largeur, largeur_espace_après)."""
    words, cur = [], []
    for text, b, i, u in para:
        for piece in re.findall(r"[^ ]+| +", text):
            if piece[0] == " ":
                if cur:
                    sp = advance(family, px, b, i, " ") * len(piece)
                    words.append((cur, sp))
                    cur = []
                elif words:
                    words[-1] = (words[-1][0], words[-1][1] + advance(family, px, b, i, " ") * len(piece))
            else:
                cur.append((piece, b, i, u))
    if cur:
        words.append((cur, 0.0))
    out = []
    for segs, sp in words:
        w = sum(advance(family, px, b, i, t) for t, b, i, _u in segs)
        out.append((segs, w, sp))
    return out


def layout_flow(blocks, family, region: QRectF, mask: ArtMask | None, margin: float,
                interligne: float, min_line_w: float = 150.0, align: str = "left") -> FlowResult:
    """blocks : [{'paras': ..., 'px': int, 'gap': float, 'family': str?}]  -> positions des mots, avec contournement."""
    res = FlowResult()
    y = region.top()
    L, R = region.left(), region.right()
    first = True
    base_family = family
    for blk in blocks:
        px = blk["px"]
        family = blk.get("family") or base_family
        fm = QFontMetricsF(make_font(family, px))
        lh = px * interligne                      # pas de ligne = ratio × taille (indépendant de la plateforme)
        asc = fm.ascent() + (lh - (fm.ascent() + fm.descent())) / 2
        if not first:
            y += blk.get("gap", 0)
        first = False
        for para in blk["paras"]:
            if not para:               # ligne vide volontaire
                y += lh
                continue
            words = _words(para, family, px, 0)
            idx = 0
            while idx < len(words):
                # intervalle libre pour cette ligne
                guard = 0
                while True:
                    x0, x1 = L, R
                    if mask is not None:
                        mn, mx = mask.extent(y, y + lh, margin)
                        if mn is not None:
                            left_w = (mn - margin) - L
                            right_w = R - (mx + margin)
                            if left_w >= 120 and right_w >= 120:
                                x0, x1 = L, L          # image au milieu : on ne coule pas de chaque côté, la ligne passe dessous
                            elif right_w >= left_w:
                                x0, x1 = max(L, mx + margin), R
                            else:
                                x0, x1 = L, min(R, mn - margin)
                    if x1 - x0 >= min_line_w or guard > 400:
                        break
                    y += max(4.0, lh * 0.25)
                    guard += 1
                x = x0
                line = []
                last_sp = 0.0
                while idx < len(words):
                    segs, w, sp = words[idx]
                    if line and x + w > x1 + 0.5:
                        break
                    line.append((segs, x))
                    x += w + sp
                    last_sp = sp
                    idx += 1
                base = y + asc
                end = x - last_sp
                off = 0.0
                if align == "center":
                    off = ((x1 - x0) - (end - x0)) / 2
                elif align == "right":
                    off = (x1 - x0) - (end - x0)
                res.max_right = max(res.max_right, end + off)
                for segs, wx in line:
                    cx = wx + off
                    for t, b, i, u in segs:
                        res.items.append(Placed(t, cx, base, px, b, i, family, u))
                        cx += advance(family, px, b, i, t)
                y += lh
    res.bottom = y
    res.fits = y <= region.bottom() + 0.5
    return res


# --------------------------------------------------------------------------- texte à dégradé
def build_block(lines, family, px, bold, italic, interligne):
    """Chemins vectoriels des lignes (centrées sur x=0, 1re ligne de base à y=0) + hauteur des capitales."""
    f = make_font(family, px, bold, italic)
    cap = QFontMetricsF(f).capHeight()
    items, total = [], QPainterPath()
    for n, line in enumerate(lines):
        lp = QPainterPath()
        lp.addText(0, 0, f, line)
        r = lp.boundingRect()
        base = n * px * interligne
        lp.translate(-r.left() - r.width() / 2, base)
        items.append([lp, base])
        total.addPath(lp)
    return items, total, cap


def fit_block(lines, family, bold, italic, zone: QRectF, max_px, min_px, interligne, pad=(8, 4)):
    """Plus grande taille telle que l'encre tienne dans la zone. Renvoie (taille, lignes, cap, ok)."""
    avail_w, avail_h = zone.width() - 2 * pad[0], zone.height() - 2 * pad[1]

    def ok(px):
        _items, total, cap = build_block(lines, family, px, bold, italic, interligne)
        # largeur : encre réelle ; hauteur : capitales (les accents peuvent déborder sans pénaliser la taille)
        return total.boundingRect().width() <= avail_w and cap + (len(lines) - 1) * px * interligne <= avail_h

    lo, hi = int(min_px), int(max_px)
    if ok(hi):
        best = hi
    else:
        best = lo
        while lo <= hi:
            mid = (lo + hi) // 2
            if ok(mid):
                best, lo = mid, mid + 1
            else:
                hi = mid - 1
    items, total, cap = build_block(lines, family, best, bold, italic, interligne)
    r = total.boundingRect()
    last_base = items[-1][1]
    dx = zone.center().x() - r.center().x()
    dy = zone.center().y() - (last_base - cap) / 2          # centré sur les capitales : ligne de base stable
    for it in items:
        it[0].translate(dx, dy)
        it[1] += dy
    return best, items, cap, ok(best)


def balanced_split(text: str):
    """Coupe un titre en 2 lignes équilibrées (sur un espace)."""
    words = text.split(" ")
    if len(words) < 2:
        return [text]
    best, best_d = None, 1e9
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        d = abs(len(a) - len(b))
        if d < best_d:
            best, best_d = [a, b], d
    return best




# --------------------------------------------------------------------------- peintures (couleur / dégradé)
def paint_of(peinture, y0: float, y1: float):
    """Peinture {'type': 'couleur'|'degrade'} -> QColor ou dégradé vertical de y0 (haut) à y1 (bas)."""
    if not peinture:
        return QColor("#000000")
    if peinture.get("type") == "degrade":
        g = QLinearGradient(0, y0, 0, y1 if y1 != y0 else y0 + 1)
        for st in peinture.get("stops", []):
            g.setColorAt(max(0.0, min(1.0, st["pos"])), QColor(st["couleur"]))
        return g
    return QColor(peinture.get("couleur", "#000000"))


def draw_underline(p: QPainter, family, px, bold, italic, x, y, text, brush):
    """Trait de soulignement sous un morceau de texte (ligne de base y)."""
    w = advance(family, px, bold, italic, text)
    th = max(1.0, px / 20.0)
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(brush)
    p.drawRect(QRectF(x, y + px * 0.09, w, th))
    p.restore()


def draw_run(p: QPainter, family, px, bold, italic, x, y, text, brush):
    """Un morceau de texte en vectoriel (gras synthétique compris) avec la peinture donnée."""
    _, _, fake = face(family, bold, italic)
    path = QPainterPath()
    path.addText(x, y, make_font(family, px, bold, italic), text)
    p.setBrush(brush)
    if fake and FAKE_BOLD_MODE == "smear":
        # gras fabriqué comme Windows/GIMP : le dessin est répété avec un léger décalage horizontal
        p.setPen(Qt.NoPen)
        dx, dy = px / FAKE_BOLD_X, px * FAKE_BOLD_Y
        n = max(2, int(dx) + 2)
        for k in range(n + 1):
            t = k / n
            p.save()
            p.translate(dx * t, dy * t)
            p.drawPath(path)
            p.restore()
    elif fake:
        p.setPen(QPen(QBrush(brush), px / FAKE_BOLD_DIV, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
    else:
        p.setPen(Qt.NoPen)
        p.drawPath(path)


# --------------------------------------------------------------------------- rendu complet
@dataclass
class Report:
    warnings: list = field(default_factory=list)
    sizes: dict = field(default_factory=dict)
    items: list = field(default_factory=list)     # éléments sélectionnables, du plus bas au plus haut


def _rect(z):
    return QRectF(z[0], z[1], z[2], z[3])


def _item(key, label, kind, cx, cy, w, h, rot=0.0, resizable=True, rotatable=False, uniform=False):
    return {"key": key, "label": label, "kind": kind, "cx": cx, "cy": cy, "w": w, "h": h, "rot": rot,
            "resizable": resizable, "rotatable": rotatable, "uniform": uniform}


def _obj_size(o, data):
    if o.get("kind") == "image":
        img = data.image(o.get("fichier"))
        if img is None:
            return 0.0, 0.0
        s = o.get("echelle", 1.0)
        return img.width() * s, img.height() * s
    return float(o.get("l", 200)), float(o.get("h", 100))


def _draw_text_object(p: QPainter, o: dict, rep: Report):
    l, h = float(o.get("l", 200)), float(o.get("h", 100))
    cad = o.get("cadre") or {}
    rect = QRectF(-l / 2, -h / 2, l, h)
    if cad.get("actif") or cad.get("fond"):
        p.save()
        if cad.get("fond"):
            p.setBrush(QColor(cad["fond"]))
        else:
            p.setBrush(Qt.NoBrush)
        if cad.get("actif"):
            ep = float(cad.get("epaisseur", 3))
            p.setPen(QPen(QColor(cad.get("couleur", "#000000")), ep, Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
            r2 = rect.adjusted(ep / 2, ep / 2, -ep / 2, -ep / 2)
        else:
            p.setPen(Qt.NoPen)
            r2 = rect
        rad = float(cad.get("rayon", 0))
        if rad > 0:
            p.drawRoundedRect(r2, rad, rad)
        else:
            p.drawRect(r2)
        p.restore()
    pad = 6 + (float(cad.get("epaisseur", 3)) if cad.get("actif") else 0)
    region = QRectF(rect.left() + pad, rect.top() + pad, max(10, l - 2 * pad), max(10, h - 2 * pad))
    fam = o.get("police", "Garamond")
    paras = parse_markup(o.get("markup", ""), base_b=o.get("gras", True), base_i=o.get("italique", False))
    if not any(paras):
        return
    align = o.get("align", "center")
    il = o.get("interligne", 1.0)

    def lay(px):
        return layout_flow([{"paras": paras, "px": px, "gap": 0}], fam, region, None, 0, il, 20.0, align)

    if o.get("taille"):
        res = lay(int(o["taille"]))
    else:
        lo, hi, best = 8, 200, 8
        while lo <= hi:
            mid = (lo + hi) // 2
            r = lay(mid)
            if r.fits and r.max_right <= region.right() + 0.5:
                best, lo = mid, mid + 1
            else:
                hi = mid - 1
        res = lay(best)
    if not res.fits:
        rep.warnings.append(tr("« {nom} » : le texte déborde de l'encart", nom=o.get("nom", tr("Encart"))))
    dy = (region.bottom() - res.bottom) / 2 if res.fits else 0.0
    brush = paint_of(o.get("couleur"), region.top(), region.bottom())
    for it in res.items:
        draw_run(p, it.family or fam, it.px, it.bold, it.italic, it.x, it.y + dy, it.text, brush)
        if it.u:
            draw_underline(p, it.family or fam, it.px, it.bold, it.italic, it.x, it.y + dy, it.text, brush)


def _draw_object(p: QPainter, o: dict, data, rep: Report):
    p.save()
    p.translate(o.get("x", 384), o.get("y", 576))
    p.rotate(o.get("rot", 0))
    if o["kind"] == "image":
        img = data.image(o.get("fichier"))
        if img is None:
            rep.warnings.append(tr("Image introuvable : {f}", f=o.get("fichier")))
        else:
            s = o.get("echelle", 1.0)
            p.scale(s, s)
            p.drawImage(QPointF(-img.width() / 2, -img.height() / 2), img)
    else:
        _draw_text_object(p, o, rep)
    p.restore()


def build_mask(objs, data, W, H):
    """Silhouette des objets « contour » (le texte les contourne) -> (ArtMask | None, marge)."""
    cont = [o for o in objs if o.get("contour") and (o["kind"] == "texte" or data.image(o.get("fichier")) is not None)]
    if not cont:
        return None, 0.0

    def paint_mask(mp):
        for o in cont:
            mp.save()
            mp.translate(o.get("x", 384), o.get("y", 576))
            mp.rotate(o.get("rot", 0))
            if o["kind"] == "image":
                im = data.image(o["fichier"])
                s = o.get("echelle", 1.0)
                mp.scale(s, s)
                mp.drawImage(QPointF(-im.width() / 2, -im.height() / 2), im)
            else:
                mp.fillRect(QRectF(-o["l"] / 2, -o["h"] / 2, o["l"], o["h"]), QColor(255, 255, 255))
            mp.restore()
    return ArtMask.from_paint(int(W), int(H), paint_mask), max(float(o.get("marge", 16)) for o in cont)


def draw_coin(p: QPainter, data, pas: dict, image_rel, x0: float, y0: float, value: str):
    """Pièce d'or « VAUT … OR » dont le coin supérieur gauche est en (x0, y0). Renvoie (largeur, hauteur)."""
    coin = data.image(image_rel)
    if coin:
        p.drawImage(QPointF(x0, y0), coin)
    cw = coin.width() if coin else 145
    chh = coin.height() if coin else 145
    cx = x0 + cw / 2
    val = strip_markup(value or "").strip()
    pf = pas.get("police", "Arial Black")
    stretch = 100
    if pf not in _families():
        pf = pas.get("police_secours", "Arial")
        stretch = pas.get("etirement_secours", 118)

    def pfont(px):
        f = QFont()
        f.setFamilies([pf] + SANS_FALLBACK)
        f.setPixelSize(int(px))
        f.setBold(True)
        f.setStretch(stretch)
        return f

    for label, base_off, size in pas.get("lignes", [["VAUT", 55, 35], [None, 93, 50], ["OR", 121, 35]]):
        txt = label if label is not None else val
        if not txt:
            continue
        px = size
        w = QFontMetricsF(pfont(px)).horizontalAdvance(txt)
        if label is None:
            maxw = pas.get("largeur_max", 112)
            while px > 14 and w > maxw:
                px -= 1
                w = QFontMetricsF(pfont(px)).horizontalAdvance(txt)
        p.setFont(pfont(px))
        p.setPen(QColor("#000000"))
        p.drawText(QPointF(cx - w / 2, y0 + base_off), txt)
    return cw, chh


def draw_placed(p: QPainter, it, family: str, brush=None, dy: float = 0.0):
    """Un mot placé par layout_flow (gras synthétique et soulignement compris)."""
    f = it.family or family
    color = brush if brush is not None else QColor("#000000")
    _, _, fake = face(f, it.bold, it.italic)
    if fake or brush is not None:
        draw_run(p, f, it.px, it.bold, it.italic, it.x, it.y + dy, it.text, color)
    else:
        p.setBrush(Qt.NoBrush)
        p.setPen(QColor("#000000"))
        p.setFont(make_font(f, it.px, it.bold, it.italic))
        p.drawText(QPointF(it.x, it.y + dy), it.text)
    if it.u:
        draw_underline(p, f, it.px, it.bold, it.italic, it.x, it.y + dy, it.text, color)


def draw_fit_text(p: QPainter, rep, key, text, zr, cfg, family, manual, peinture, label):
    """Texte (1+ lignes) ajusté dans la zone zr = [x, y, l, h], rempli d'une peinture (couleur ou dégradé)."""
    zone = _rect(zr)
    rep.items.append(_item(key, label, "struct", zone.center().x(), zone.center().y(), zone.width(), zone.height(), 0, True))
    text = strip_markup(text).strip()
    if not text or not cfg:
        return
    lines = [s.strip() for s in text.split("\n") if s.strip()]
    bold, italic = cfg.get("gras", False), cfg.get("italique", False)
    il = cfg.get("interligne", 0.8)
    mx = cfg.get("taille_max", 80)
    if manual:
        mx = mn = manual
    else:
        mn = cfg.get("taille_min", 14)
    pad = tuple(cfg.get("pad", (8, 4)))
    best = fit_block(lines, family, bold, italic, zone, mx, mn, il, pad)
    if len(lines) == 1 and cfg.get("deux_lignes_auto") and not manual and best[0] < mx:
        two = balanced_split(lines[0])
        if len(two) == 2:
            alt = fit_block(two, family, bold, italic, zone, mx, mn, il, pad)
            if alt[0] >= best[0] * cfg.get("gain_deux_lignes", 1.15):
                best = alt
    size, items, cap, ok = best
    rep.sizes[key] = size
    if not ok:
        rep.warnings.append(tr("« {nom} » ne tient pas dans sa zone (taille minimale atteinte)", nom=label))
    p.setPen(Qt.NoPen)
    for lp, base in items:
        p.setBrush(paint_of(peinture, base - cap, base))
        p.drawPath(lp)


def render_card(card: dict, data, scale: float = 1.0, with_report: bool = False):
    """Rend une carte : le modèle (type) liste les modules à dessiner, du fond vers le dessus (voir modules.py)."""
    t = data.types.get(card.get("type")) or data.type_of(None)
    if not t:
        rep = Report()
        img = QImage(768, 1152, QImage.Format_ARGB32_Premultiplied)
        img.fill(QColor("#303030"))
        rep.warnings.append(tr("Type de carte introuvable"))
        return (img, rep) if with_report else img
    from .modules import render_model
    return render_model(card, data, t, scale, with_report)


STRUCT_NAMES = {"haut": N_("Texte du haut"), "titre": N_("Titre"), "bas": N_("Texte du bas")}
