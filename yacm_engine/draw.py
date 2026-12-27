"""Primitives de dessin du moteur (texte ajusté, flux autour d'objets, masques, peintures) — aucune notion de jeu ici."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from .i18n import tr
from .alignement import aligner_bloc, ep_contour
from .peintre import proteger

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontDatabase, QFontMetricsF, QImage, QLinearGradient,
                           QPainter, QPainterPath, QPen)

# --------------------------------------------------------------------------- polices
_font_cache: dict[tuple, QFont] = {}
_adv_cache: dict[tuple, float] = {}
FAKE_BOLD_DIV = 30.0
FAKE_BOLD_MODE = "smear"     # 'smear' = épaississement horizontal (rendu Windows), 'stroke' = contour
FAKE_BOLD_X = 24.0           # décalage = taille / FAKE_BOLD_X
FAKE_BOLD_Y = 1 / 60
SANS_FALLBACK = ["Arial", "Liberation Sans", "Helvetica", "DejaVu Sans"]
ESPACE_LIGNES_DEFAUT = 0.14               # interligne auto : espace minimal entre deux lignes, en part de la hauteur des capitales
GAIN_DEUX_LIGNES_DEFAUT = 1.15           # gain de taille minimal pour passer un titre sur deux lignes
POLICE_REPLI = SANS_FALLBACK[0]          # police par défaut quand ni la carte ni le pack n'en déclarent


_faces: dict[tuple, tuple] = {}
_fam_cache: list = []


def _families():
    if not _fam_cache:
        _fam_cache.append(set(QFontDatabase.families()))
    return _fam_cache[0]


def face(family: str, bold: bool, italic: bool):
    """(gras_réel, italique_réel, gras_synthétique) : une famille peut ne pas avoir de gras-italique,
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


def make_font(family: str | None, px: int, bold=False, italic=False) -> QFont:
    family = family or POLICE_REPLI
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


# --------------------------------------------------------------------------- sans accents
_LIGATURES = str.maketrans({"Œ": "OE", "œ": "oe", "Æ": "AE", "æ": "ae"})


def sans_accents(texte: str) -> str:
    """Texte sans signes diacritiques (É→E, Ç→C…) ; les ligatures s'écrivent en deux lettres (Œ→OE). Les autres signes sont gardés."""
    import unicodedata
    t = str(texte).translate(_LIGATURES)
    return unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c)))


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
        proteger(p, fn, p)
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

    def x_extent(self):
        """(x min, x max) de toute la silhouette, ou (None, None) ; calculé une fois (les plages ne changent plus après la construction)."""
        hit = getattr(self, "_x_extent", None)
        if hit is None:
            rs = [r for r in self.rows if r]
            hit = self._x_extent = (min(r[0] for r in rs), max(r[1] for r in rs)) if rs else (None, None)
        return hit

    def au_milieu(self, L: float, R: float, margin: float, mini: float = 120.0) -> bool:
        """Vrai si l'illustration, prise EN ENTIER, laisse au moins `mini` px de chaque côté : le texte ne coule alors d'aucun côté (les lignes
        passent dessous). Décidé sur la silhouette entière et non ligne par ligne : une image collée au bord opposé mais étroite par endroits
        (anneau, crochet…) ferait sinon sauter des lignes là où elle s'amincit."""
        mn, mx = self.x_extent()
        return mn is not None and (mn - margin) - L >= mini and R - (mx + margin) >= mini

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
    milieu: bool = False         # une image « au milieu » a fait passer les lignes dessous (voir `layout_flow(cote=True)`)


def _words(para, family, px):
    """Découpe un paragraphe en mots insécables : ([(texte,gras,italique)...], largeur, largeur_espace_après)."""
    words, cur = [], []
    for text, b, i, u in para:
        for piece in re.findall(r"[^ \t]+| +|\t", text):
            if piece == "\t":                                 # tabulation : marqueur (segs None) que le placement des lignes résout
                if cur:
                    words.append((cur, 0.0))
                    cur = []
                words.append((None, 0.0))
            elif piece[0] == " ":
                if cur:
                    sp = advance(family, px, b, i, " ") * len(piece)
                    words.append((cur, sp))
                    cur = []
                elif words and words[-1][0] is not None:
                    words[-1] = (words[-1][0], words[-1][1] + advance(family, px, b, i, " ") * len(piece))
            else:
                cur.append((piece, b, i, u))
    if cur:
        words.append((cur, 0.0))
    out = []
    for segs, sp in words:
        if segs is None:
            out.append((None, 0.0, 0.0))
            continue
        w = sum(advance(family, px, b, i, t) for t, b, i, _u in segs)
        out.append((segs, w, sp))
    return out


def _retrait(para):
    """Tabulations en tête de paragraphe : (nombre, paragraphe sans elles). Le paragraphe entier est alors décalé de ce nombre de crans."""
    n, out = 0, list(para)
    while out:
        t, b, i, u = out[0]
        reste = t.lstrip("\t")
        n += len(t) - len(reste)
        if reste:
            out[0] = (reste, b, i, u)
            break
        out.pop(0)
    return n, out


LARGEUR_MIN_EXPLICITE = 160.0       # (px) largeur minimale d'une colonne de texte quand le mode de contour est choisi à la main ; valeur de repli sans seuils

# Seuils de mise en page : fractions de la largeur de la carte ; le pack peut les fixer en pixels (pack.json : defauts.mise_en_page).
SEUILS_FRACTION = {"milieu_min": 0.15625,        # espace libre de chaque côté qui fait d'une image une image « au milieu »
                   "ligne_min": 0.1953125,       # largeur minimale d'une ligne de texte quand le type n'en donne pas
                   "colonne_min": 0.20833}       # largeur minimale d'une colonne quand le mode de contour est choisi à la main
GAIN_COTE_DEFAUT = 1.15                          # gain de taille minimal pour préférer le texte à côté d'une grande image


def seuils_mise_en_page(largeur_carte: float, reglages: dict | None = None) -> dict:
    """{milieu_min, ligne_min, colonne_min (px), gain_cote} pour une carte de cette largeur, avec les valeurs du pack par-dessus."""
    s = {k: largeur_carte * f for k, f in SEUILS_FRACTION.items()}
    s["gain_cote"] = GAIN_COTE_DEFAUT
    for k, v in (reglages or {}).items():
        if k in s and isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            s[k] = float(v)
    return s
MODES_CONTOUR = ("auto", "dessous", "cote", "gauche", "droite", "deux")
# auto    : comportement habituel (image au milieu : lignes dessous, ou à côté si le texte ne tient pas ; image sur un côté : texte de l'autre côté)
# dessous : aucune ligne à hauteur de l'image          cote   : texte à côté, du côté le plus large de l'image
# gauche  : texte à gauche de l'image seulement        droite : texte à droite de l'image seulement
# deux    : texte à gauche PUIS à droite sur chaque ligne (habillage des deux côtés)


class MaskSet:
    """Silhouettes des objets « contour », une par objet, chacune avec SON mode et SA marge : chaque image pose ses propres restrictions au texte.
    Reprend l'interface d'un ArtMask (extent, x_extent, au_milieu : silhouette réunie) pour les appelants qui n'en ont pas besoin."""

    def __init__(self, items):
        self.items = items                               # [(ArtMask, mode, marge)]

    def extent(self, y, y2, m=0.0):
        mn = mx = None
        for mask, _mode, _m in self.items:
            a, b = mask.extent(y, y2, m)
            if a is not None:
                mn, mx = (a if mn is None else min(mn, a)), (b if mx is None else max(mx, b))
        return mn, mx

    def x_extent(self):
        ex = [mask.x_extent() for mask, _m, _g in self.items]
        ex = [e for e in ex if e[0] is not None]
        return (min(e[0] for e in ex), max(e[1] for e in ex)) if ex else (None, None)

    def au_milieu(self, L, R, margin, mini=120.0):
        mn, mx = self.x_extent()
        return mn is not None and (mn - margin) - L >= mini and R - (mx + margin) >= mini

    def milieu_auto(self, L, R, mini=120.0) -> bool:
        """Une image en mode auto est « au milieu » (le texte passe dessous)."""
        return any(mode == "auto" and mask.au_milieu(L, R, m, mini) for mask, mode, m in self.items)

    def libres(self, y, y2, L, R, min_w, cote=False, mini=120.0, colonne_min=LARGEUR_MIN_EXPLICITE):
        """Intervalles (x0, x1) où une ligne [y, y2] peut se placer, de gauche à droite (au moins `min_w` de large)."""
        bloques, explicite = [], False
        for mask, mode, m in self.items:
            mn, mx = mask.extent(y, y2, m)
            if mn is None:
                continue
            explicite = explicite or mode != "auto"
            if mode == "auto":
                if mask.au_milieu(L, R, m, mini):
                    mode = "cote" if cote else "dessous"
                else:
                    mode = "droite" if R - (mx + m) >= (mn - m) - L else "gauche"
            if mode == "cote":
                gmn, gmx = mask.x_extent()
                mode = "droite" if R - (gmx + m) >= (gmn - m) - L else "gauche"
            if mode == "dessous":
                bloques.append((L, R))
            elif mode == "gauche":
                bloques.append((mn - m, R))
            elif mode == "droite":
                bloques.append((L, mx + m))
            else:                                        # deux côtés
                bloques.append((mn - m, mx + m))
        libres, x = [], L
        for a, b in sorted(bloques):
            if a > x:
                libres.append((x, min(a, R)))
            x = max(x, b)
        if x < R:
            libres.append((x, R))
        if explicite:                                    # mode choisi par l'utilisateur : une colonne étroite est acceptée (largeur minimale du type réduite)
            min_w = min(min_w, colonne_min)
        return [(a, b) for a, b in libres if b - a >= min_w]


def layout_flow(blocks, family, region: QRectF, mask: ArtMask | None, margin: float,
                interligne: float, min_line_w: float | None = None, align: str = "left", cote: bool = False,
                seuils: dict | None = None, tabulation: float = 2.0) -> FlowResult:
    """blocks : [{'paras': ..., 'px': int, 'gap': float, 'family': str?}]  -> positions des mots, avec contournement.
    `cote` : une image « au milieu » (au moins `seuils['milieu_min']` px libres de chaque côté) fait normalement passer les lignes dessous ; avec `cote=True`, le texte
    coule au contraire du côté le plus large de la silhouette entière, en suivant son contour (choisi quand l'autre mode ne tient pas).
    Tabulation (caractère \\t) : un cran = `tabulation` × la taille du texte (en cadratins). Au milieu d'une ligne, elle saute au taquet suivant (comptés depuis le bord
    gauche de la zone) ; en tête de paragraphe, elle décale le paragraphe entier (toutes ses lignes) d'un cran par tabulation."""
    try:                                                   # largeur de tabulation invalide (absente, texte, <= 0, infinie) : 2 cadratins
        tab_em = float(tabulation)
    except (TypeError, ValueError):
        tab_em = 2.0
    if not 0 < tab_em < 100:
        tab_em = 2.0
    res = FlowResult()
    y = region.top()
    L, R = region.left(), region.right()
    sv = seuils or {"milieu_min": 120.0, "ligne_min": 150.0, "colonne_min": LARGEUR_MIN_EXPLICITE}          # sans seuils : valeurs en pixels d'origine
    if min_line_w is None:
        min_line_w = sv["ligne_min"]
    jeu = mask if isinstance(mask, MaskSet) else None            # un jeu de silhouettes : chaque image a son mode
    milieu = (jeu.milieu_auto(L, R, sv["milieu_min"]) if jeu else mask is not None and mask.au_milieu(L, R, margin, sv["milieu_min"]))
    res.milieu = milieu and not cote
    cote_fixe = None                                  # None : côté choisi ligne par ligne ; sinon « le texte coule à droite » (bool) pour toute l'image
    if milieu and cote and jeu is None:
        gmn, gmx = mask.x_extent()
        cote_fixe = R - (gmx + margin) >= (gmn - margin) - L         # côté le plus large de l'image entière
        milieu = False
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
        cran = max(1.0, tab_em * px)
        for para in blk["paras"]:
            nb_retrait, para = _retrait(para)
            if not para:               # ligne vide volontaire
                y += lh
                continue
            words = _words(para, family, px)
            idx = 0
            while idx < len(words):
                # intervalle libre pour cette ligne
                guard = 0
                while True:
                    x0, x1 = L, R
                    if jeu is not None:
                        segs_libres = jeu.libres(y, y + lh, L, R, min_line_w, cote, sv["milieu_min"], sv["colonne_min"])
                        if segs_libres or guard > 400:
                            x0, x1 = segs_libres[0] if segs_libres else (L, R)
                            break
                        y += max(4.0, lh * 0.25)
                        guard += 1
                        continue
                    if mask is not None:
                        mn, mx = mask.extent(y, y + lh, margin)
                        if mn is not None:
                            left_w = (mn - margin) - L
                            right_w = R - (mx + margin)
                            if milieu:
                                x0, x1 = L, L          # image au milieu : on ne coule pas de chaque côté, la ligne passe dessous
                            elif (right_w >= left_w if cote_fixe is None else cote_fixe):
                                x0, x1 = max(L, mx + margin), R
                            else:
                                x0, x1 = L, min(R, mn - margin)
                    if x1 - x0 >= min_line_w or guard > 400:
                        break
                    y += max(4.0, lh * 0.25)
                    guard += 1
                x = x0 + (nb_retrait * cran if nb_retrait * cran <= 0.5 * (x1 - x0) else 0.0)     # retrait ignoré seulement s'il mange plus de la moitié de la place
                line = []
                last_sp = 0.0
                while idx < len(words):
                    segs, w, sp = words[idx]
                    if segs is None:                              # tabulation : taquet suivant s'il tient dans la ligne, sinon ignorée
                        nx = L + (math.floor((x - L) / cran + 1e-6) + 1) * cran
                        if nx <= x1:
                            x = nx
                            last_sp = 0.0
                        idx += 1
                        continue
                    if line and x + w > x1 + 0.5:
                        break
                    line.append((segs, x))
                    x += w + sp
                    last_sp = sp
                    idx += 1
                base = y + asc
                end = x - last_sp
                suite = []                                       # segments suivants de la même ligne (« deux côtés », image au milieu d'une ligne)
                if jeu is not None and len(segs_libres) > 1 and idx < len(words):
                    for sx0, sx1 in segs_libres[1:]:
                        sx = sx0
                        seg_line = []
                        while idx < len(words):
                            segs, w, sp = words[idx]
                            if segs is None:
                                idx += 1
                                continue
                            if sx + w > sx1 + 0.5:
                                break
                            seg_line.append((segs, sx))
                            sx += w + sp
                            idx += 1
                        if seg_line:
                            suite.append(seg_line)
                            res.max_right = max(res.max_right, sx)
                        if idx >= len(words):
                            break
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
                for seg_line in suite:
                    for segs, wx in seg_line:
                        cx = wx
                        for t, b, i, u in segs:
                            res.items.append(Placed(t, cx, base, px, b, i, family, u))
                            cx += advance(family, px, b, i, t)
                y += lh
    res.bottom = y
    res.fits = y <= region.bottom() + 0.5
    return res


# --------------------------------------------------------------------------- texte à dégradé
COUNT_DESCENDERS = True      # les jambages (j, g, p, q, y…) comptent dans la hauteur ajustée et le centrage ; un pack peut le désactiver (defauts.compter_jambages)


# Mises en forme déjà calculées : mettre un texte en tracés (addText) est le poste le plus coûteux du rendu ; quand seule une image
# ou une zone bouge, les textes inchangés se réutilisent tels quels. Les tracés sont toujours rendus en copie (QPainterPath est copy-on-write).
_CACHE_MAX = 4000
_block_cache: dict = {}
_fit_cache: dict = {}
_run_cache: dict = {}


def _remember(cache: dict, key, value):
    if len(cache) >= _CACHE_MAX:
        cache.pop(next(iter(cache)))
    cache[key] = value
    return value


def build_block(lines, family, px, bold, italic, interligne):
    """Chemins vectoriels des lignes (centrées sur x=0, 1re ligne de base à y=0) + hauteur des capitales."""
    key = (tuple(lines), family, px, bold, italic, interligne)
    hit = _block_cache.get(key)
    if hit is None:
        hit = _remember(_block_cache, key, _build_block(lines, family, px, bold, italic, interligne))
    items, total, cap = hit
    return [[QPainterPath(lp), base] for lp, base in items], total, cap


def _build_block(lines, family, px, bold, italic, interligne):
    """`interligne` : rapport fixe de la taille (0,68), ou ("auto", e) : le pas des lignes se calcule sur l'encre réelle, de façon que
    l'espace entre le bas d'une ligne et le haut de la suivante (accents, jambages compris) soit au moins e × la hauteur des capitales."""
    f = make_font(family, px, bold, italic)
    cap = QFontMetricsF(f).capHeight()
    chemins = []
    for line in lines:
        lp = QPainterPath()
        lp.addText(0, 0, f, line)
        chemins.append(lp)
    if isinstance(interligne, tuple):
        e = float(interligne[1])
        hauts = [-lp.boundingRect().top() for lp in chemins]               # encre au-dessus de la ligne de base
        bas = [lp.boundingRect().bottom() for lp in chemins]               # encre au-dessous
        ep = float(interligne[2]) if len(interligne) > 2 else 0.0      # contour : il ne doit pas recouvrir l'encre de la ligne voisine
        pas = max([bas[i] + hauts[i + 1] + e * cap + ep for i in range(len(chemins) - 1)] + [0.0])      # le même pas partout : le plus exigeant des couples
    else:
        pas = px * interligne
    items, total = [], QPainterPath()
    for n, lp in enumerate(chemins):
        r = lp.boundingRect()
        base = n * pas
        lp.translate(-r.left() - r.width() / 2, base)
        items.append([lp, base])
        total.addPath(lp)
    return items, total, cap


def _descent(items) -> float:
    """Profondeur de l'encre sous la ligne de base de la dernière ligne (jambages : j, g, p, q, y…)."""
    if not COUNT_DESCENDERS or not items:
        return 0.0
    path, base = items[-1]
    return max(0.0, path.boundingRect().bottom() - base)


def fit_block(lines, family, bold, italic, zone: QRectF, max_px, min_px, interligne, pad=(8, 4)):
    """Plus grande taille telle que l'encre tienne dans la zone. Renvoie (taille, lignes, cap, ok)."""
    key = (tuple(lines), family, bold, italic, zone.getRect(), max_px, min_px, interligne, tuple(pad))
    hit = _fit_cache.get(key)
    if hit is None:
        hit = _remember(_fit_cache, key, _fit_block(lines, family, bold, italic, zone, max_px, min_px, interligne, pad))
    best, items, cap, ok = hit
    return best, [[QPainterPath(lp), base] for lp, base in items], cap, ok


def _fit_block(lines, family, bold, italic, zone: QRectF, max_px, min_px, interligne, pad=(8, 4)):
    avail_w, avail_h = zone.width() - 2 * pad[0], zone.height() - 2 * pad[1]

    def ok(px):
        _items, total, cap = build_block(lines, family, px, bold, italic, interligne)
        # largeur : encre réelle ; hauteur : capitales + jambages de la dernière ligne
        # (les accents au-dessus des capitales peuvent déborder sans pénaliser la taille)
        return (total.boundingRect().width() <= avail_w
                and cap + _descent(_items) + _items[-1][1] <= avail_h)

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
    dy = zone.center().y() - (last_base - cap + _descent(items)) / 2     # centré sur capitales + jambages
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


def draw_outline(p: QPainter, path: QPainterPath, base: float, cap: float, peinture, contour: dict) -> None:
    """Contour de texte : {"ep": px autour du texte, "peinture": {"type": "texte"} (même dégradé que le texte, étendu au contour)
    | couleur | dégradé}. Tracé sous le remplissage : seule la moitié extérieure du trait reste visible."""
    ep = max(0.0, min(200.0, float(contour.get("ep", 10) or 0)))
    if ep <= 0:
        return
    pe = contour.get("peinture") or {"type": "couleur", "couleur": "#000000"}
    if pe.get("type") == "texte":
        pe = peinture or {"type": "couleur", "couleur": "#000000"}
    brush = paint_of(pe, base - cap - ep, base + ep)          # le dégradé du texte s'étend jusqu'au bord du contour
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QBrush(brush), ep * 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPath(path)


def draw_path(p: QPainter, path: QPainterPath, px, brush, fake: bool):
    """Dessine un tracé de texte ; `fake` = gras synthétique (famille sans gras-italique)."""
    p.setBrush(brush)
    if fake and FAKE_BOLD_MODE == "smear":
        # gras fabriqué comme Windows : le dessin est répété avec un léger décalage horizontal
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


def draw_run(p: QPainter, family, px, bold, italic, x, y, text, brush):
    """Un morceau de texte en vectoriel (gras synthétique compris) avec la peinture donnée."""
    _, _, fake = face(family, bold, italic)
    key = (family, px, bold, italic, text, x, y)           # position comprise : le tracé est exactement celui d'un calcul neuf
    path = _run_cache.get(key)
    if path is None:
        path = QPainterPath()
        path.addText(x, y, make_font(family, px, bold, italic), text)
        _remember(_run_cache, key, path)
    draw_path(p, path, px, brush, fake)


# --------------------------------------------------------------------------- rendu complet
@dataclass
class Report:
    warnings: list = field(default_factory=list)
    sizes: dict = field(default_factory=dict)
    items: list = field(default_factory=list)     # éléments sélectionnables, du plus bas au plus haut
    marge: tuple | None = None                     # (décalage x, décalage y, échelle) du dessin dans la carte, si le style a une marge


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


def _silhouette_objet(p: QPainter, o: dict, data):
    """Dessine la silhouette pleine d'un objet (image ou rectangle d'encart) dans le repère courant de p."""
    p.save()
    p.translate(o.get("x", 384), o.get("y", 576))
    p.rotate(o.get("rot", 0))
    if o["kind"] == "image":
        im = data.image(o["fichier"])
        s = o.get("echelle", 1.0)
        p.scale(s, s)
        p.drawImage(QPointF(-im.width() / 2, -im.height() / 2), im)
    else:
        p.fillRect(QRectF(-o["l"] / 2, -o["h"] / 2, o["l"], o["h"]), QColor(255, 255, 255))
    p.restore()


def _obstacles_encart(o: dict, objets, data, l: float, h: float):
    """(MaskSet | None, marge, décalage) des objets « contour » que le texte de l'encart `o` évite, dans un calque aux dimensions de l'encart
    (plus une bordure égale à la marge) : le coin haut-gauche de l'encart est en (décalage, décalage), l'encart tourné est ramené à l'horizontale."""
    autres = [x for x in objets or [] if x is not o and x.get("id") != o.get("id") and x.get("contour")
              and (x["kind"] == "texte" or data.image(x.get("fichier")) is not None)]
    if not autres:
        return None, 0.0, 0
    marge = max(float(x.get("marge", 16)) for x in autres)
    pad = int(marge) + 2
    W, H = int(l) + 2 * pad, int(h) + 2 * pad

    def peindre(mp, x):
        mp.translate(pad + l / 2, pad + h / 2)               # repère de l'encart
        mp.rotate(-o.get("rot", 0))
        mp.translate(-o.get("x", 384), -o.get("y", 576))     # repère de la carte
        _silhouette_objet(mp, x, data)
    jeu = MaskSet([(ArtMask.from_paint(W, H, lambda mp, x=x: peindre(mp, x)),
                    x.get("contour_mode") if x.get("contour_mode") in MODES_CONTOUR else "auto", float(x.get("marge", 16))) for x in autres])
    return jeu, marge, pad


def _draw_text_object(p: QPainter, o: dict, rep: Report, data=None, objets=None, largeur_carte=None):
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
    fam = o.get("police") or POLICE_REPLI
    paras = parse_markup(o.get("markup", ""), base_b=o.get("gras", True), base_i=o.get("italique", False))
    if not any(paras):
        return
    align = o.get("align", "center")
    il = o.get("interligne", 1.0)
    jeu, marge, off = _obstacles_encart(o, objets, data, l, h) if (o.get("evite") and data is not None) else (None, 0.0, 0)
    if jeu is not None:                                  # le texte évite les images : mise en page dans le repère du calque d'obstacles
        dx, dy0 = l / 2 + off, h / 2 + off
        region = QRectF(region.left() + dx, region.top() + dy0, region.width(), region.height())
        sv = seuils_mise_en_page(largeur_carte) if largeur_carte else None
        mini = max(20.0, min(sv["ligne_min"] if sv else 150.0, 0.35 * region.width()))
    else:
        dx = dy0 = 0.0
        sv, mini = None, 20.0

    def lay(px):
        return layout_flow([{"paras": paras, "px": px, "gap": 0}], fam, region, jeu, marge if jeu else 0, il, mini, align, seuils=sv)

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
    dy = (region.bottom() - res.bottom) / 2 if (res.fits and jeu is None) else 0.0       # avec obstacles : pas de centrage vertical (les lignes suivent les espaces libres)
    brush = paint_of(o.get("couleur"), region.top() - dy0, region.bottom() - dy0)
    for it in res.items:
        draw_run(p, it.family or fam, it.px, it.bold, it.italic, it.x - dx, it.y + dy - dy0, it.text, brush)
        if it.u:
            draw_underline(p, it.family or fam, it.px, it.bold, it.italic, it.x - dx, it.y + dy - dy0, it.text, brush)


def _draw_object(p: QPainter, o: dict, data, rep: Report, objets=None, largeur_carte=None):
    """Dessine un objet libre. `objets` (tous les objets visibles de la carte) et `largeur_carte` servent aux encarts qui évitent les images."""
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
        _draw_text_object(p, o, rep, data, objets, largeur_carte)
    p.restore()


_mask_cache: list = [None, None]


def build_mask(objs, data, W, H):
    """Silhouette des objets « contour » (le texte les contourne) -> (ArtMask | None, marge)."""
    cont = [o for o in objs if o.get("contour") and (o["kind"] == "texte" or data.image(o.get("fichier")) is not None)]
    if not cont:
        return None, 0.0

    key = (int(W), int(H), tuple((o["kind"], o.get("fichier"), (data.image(o["fichier"]).cacheKey() if o["kind"] == "image" else 0),
                                 o.get("x", 384), o.get("y", 576), o.get("rot", 0), o.get("echelle", 1.0), o.get("l"), o.get("h"),
                                 o.get("contour_mode"), o.get("marge", 16)) for o in cont))
    marge = max(float(o.get("marge", 16)) for o in cont)
    if _mask_cache[0] == key:                           # rien de ce qui compte n'a bougé : même silhouette (déplacer un autre élément)
        return _mask_cache[1], marge

    def paint_mask(mp, objets):
        for o in objets:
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
    jeu = MaskSet([(ArtMask.from_paint(int(W), int(H), lambda mp, o=o: paint_mask(mp, [o])),
                    o.get("contour_mode") if o.get("contour_mode") in MODES_CONTOUR else "auto", float(o.get("marge", 16))) for o in cont])
    _mask_cache[:] = [key, jeu]
    return jeu, marge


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


MAX_PX = 2000          # une carte fait ~1000 px de haut : au-delà, une taille ne sert qu'à geler le rendu (fichier édité à la main)


def clamp_px(v, default=None):
    """Taille de police en pixels bornée à [1, MAX_PX] ; défaut si ce n'est pas un nombre."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return default if v != v else min(max(v, 1.0), float(MAX_PX))


def draw_fit_text(p: QPainter, rep, key, text, zr, cfg, family, manual, peinture, label, contour=None, rot=None):
    """Texte (1+ lignes) ajusté dans la zone zr = [x, y, l, h], rempli d'une peinture (couleur ou dégradé). `rot` : angle (degrés) autour du centre de la zone ; None = le nœud ne gère pas la rotation (élément non tournable)."""
    zone = _rect(zr)
    rep.items.append(_item(key, label, "struct", zone.center().x(), zone.center().y(), zone.width(), zone.height(), rot or 0.0, True, rot is not None))
    text = strip_markup(text).strip()
    if not text or not cfg:
        return
    if not rot:
        _fit_text_dessin(p, rep, key, text, zone, cfg, family, manual, peinture, label, contour)
        return
    p.save()
    p.translate(zone.center())
    p.rotate(rot)
    p.translate(-zone.center())
    try:
        _fit_text_dessin(p, rep, key, text, zone, cfg, family, manual, peinture, label, contour)
    finally:
        p.restore()


def _fit_text_dessin(p, rep, key, text, zone, cfg, family, manual, peinture, label, contour):
    if cfg.get("sans_accents"):               # option du champ : le texte saisi garde ses accents, seul le dessin les retire
        text = sans_accents(text)
    lines = [s.strip() for s in text.split("\n") if s.strip()]
    bold, italic = cfg.get("gras", False), cfg.get("italique", False)
    il = cfg.get("interligne", 0.8)
    if cfg.get("interligne_auto"):            # pas des lignes calculé sur l'encre (voir _build_block), avec l'espace voulu entre les lignes
        il = ("auto", cfg.get("espace_lignes") or ESPACE_LIGNES_DEFAUT, ep_contour(contour))
    mx = clamp_px(cfg.get("taille_max", 80), 80)
    manual = clamp_px(manual)
    if manual:
        mx = mn = manual
    else:
        mn = clamp_px(cfg.get("taille_min", 14), 14)
    pad = tuple(cfg.get("pad", (8, 4)))
    best = fit_block(lines, family, bold, italic, zone, mx, mn, il, pad)
    if len(lines) == 1 and cfg.get("deux_lignes_auto") and not manual and best[0] < mx:
        two = balanced_split(lines[0])
        if len(two) == 2:
            alt = fit_block(two, family, bold, italic, zone, mx, mn, il, pad)
            if alt[0] >= best[0] * (cfg.get("gain_deux_lignes") or GAIN_DEUX_LIGNES_DEFAUT):
                best = alt
    size, items, cap, ok = aligner_bloc(best, zone, pad, cfg.get("alignement"), cfg.get("alignement_v"), _descent)
    rep.sizes[key] = size
    if not ok:
        rep.warnings.append(tr("« {nom} » ne tient pas dans sa zone (taille minimale atteinte)", nom=label))
    p.setPen(Qt.NoPen)
    fake = face(family, bold, italic)[2]      # gras + italique sur une famille sans gras-italique : gras synthétique
    under = bool(cfg.get("souligne", False))
    for lp, base in items:
        brush = paint_of(peinture, base - cap, base)
        if contour:
            draw_outline(p, lp, base, cap, peinture, contour)
        draw_path(p, lp, size, brush, fake)
        if under:        # trait sous la ligne, de la largeur de l'encre, même peinture que le texte
            r = lp.boundingRect()
            th = max(1.0, size / 14.0)
            p.setPen(Qt.NoPen)
            p.setBrush(brush)
            p.drawRect(QRectF(r.left(), base + size * 0.09, r.width(), th))


# noms publics (les anciens noms avec « _ » restent pour les scripts existants)
item, obj_size, draw_object, rect = _item, _obj_size, _draw_object, _rect
families = _families


def reset_caches() -> None:
    """À appeler quand les polices changent (rechargement du pack)."""
    _mask_cache[:] = [None, None]
    _block_cache.clear()
    _fit_cache.clear()
    _run_cache.clear()
    _font_cache.clear()
    _adv_cache.clear()
    _faces.clear()
    _fam_cache.clear()
