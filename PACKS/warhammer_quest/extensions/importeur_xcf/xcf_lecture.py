"""Lecteur XCF (GIMP 2.10 / 3.x, versions 0 à 19) — bibliothèque standard uniquement (struct, zlib, xml).

Lit l'arbre des calques (groupes compris), la visibilité, les décalages, les textes (parasite « gimp-text-layer ») et, à la demande,
les pixels d'un calque (8 bits par canal, compression RLE ou aucune). Aucune dépendance à Qt : le module est testable seul.
"""
from __future__ import annotations

import hashlib
import re
import struct
from collections import OrderedDict
import xml.etree.ElementTree as ET
from dataclasses import dataclass

PROP_OPACITE, PROP_VISIBLE, PROP_DECALAGE, PROP_COMPRESSION, PROP_PARASITES, PROP_GROUPE, PROP_CHEMIN = 6, 8, 15, 17, 21, 29, 30


class XcfError(Exception):
    """Fichier illisible ou non pris en charge (message destiné à l'utilisateur)."""


@dataclass
class Segment:
    """Un morceau de texte d'un calque texte, avec sa mise en forme."""
    texte: str
    gras: bool = False
    italique: bool = False
    souligne: bool = False
    taille: float | None = None          # points
    couleur: str | None = None           # « #rrggbb »
    police: str | None = None


@dataclass
class Calque:
    index: int
    nom: str
    x: int
    y: int
    w: int
    h: int
    visible: bool
    opacite: float
    groupe: bool
    chemin: tuple
    parents: tuple = ()                  # noms des groupes parents, du plus haut au plus proche
    visible_effectif: bool = True        # visible ET tous les groupes parents visibles
    segments: list[Segment] | None = None   # None si ce n'est pas un calque texte
    _hier: int = 0                       # position de la hiérarchie de pixels (interne)

    @property
    def est_texte(self) -> bool:
        return self.segments is not None

    @property
    def texte(self) -> str:
        return "".join(s.texte for s in self.segments or [])


MAX_PIXELS_CALQUE = 64_000_000          # 8000 × 8000 : au-delà, l'en-tête est considéré comme corrompu
CACHE_MAX_OCTETS = 96 * 1024 * 1024     # mémoire maximale des calques décodés gardés pour la reconnaissance


class Document:
    def __init__(self, data: bytes, nom: str = ""):
        self.nom = nom
        self._b = data
        self._cache_px: OrderedDict = OrderedDict()
        self._cache_octets = 0
        self.empreinte = hashlib.sha1(data).hexdigest()           # identifie le fichier (détection d'un réimport)
        if data[:9] != b"gimp xcf " or len(data) < 30:
            raise XcfError("Ce fichier n'est pas un XCF.")
        try:
            self.version = 0 if data[9:13] == b"file" else int(data[10:13])
        except ValueError:
            raise XcfError("Version XCF illisible.")
        if self.version > 19:
            raise XcfError(f"Version XCF {self.version} trop récente pour ce lecteur (jusqu'à 19).")
        try:
            self._lire()
        except (struct.error, IndexError, UnicodeDecodeError) as exc:
            raise XcfError(f"Fichier XCF tronqué ou corrompu ({exc}).")

    # ---------------------------------------------------------------- primitives
    def _u32(self, o): return struct.unpack_from(">I", self._b, o)[0]

    def _ptr(self, o):
        return (struct.unpack_from(">Q", self._b, o)[0], 8) if self.version >= 11 else (self._u32(o), 4)

    def _chaine(self, o):
        n = self._u32(o)
        return ((self._b[o + 4:o + 4 + max(n - 1, 0)].decode("utf-8", "replace"), o + 4 + n) if n else ("", o + 4))

    def _props(self, o):
        out = {}
        while True:
            t, n = self._u32(o), self._u32(o + 4)
            d = self._b[o + 8:o + 8 + n]
            o += 8 + n
            if t == 0:
                return out, o
            out.setdefault(t, []).append(d)

    # ---------------------------------------------------------------- structure
    def _lire(self):
        o = 14
        self.largeur, self.hauteur, self.base = self._u32(o), self._u32(o + 4), self._u32(o + 8)
        o += 12
        self.precision = None
        if self.version >= 4:
            self.precision = self._u32(o)
            o += 4
        props, o = self._props(o)
        self.compression = struct.unpack(">B", props[PROP_COMPRESSION][0])[0] if PROP_COMPRESSION in props else 1
        ptrs = []
        while True:
            p, sz = self._ptr(o)
            o += sz
            if p == 0:
                break
            ptrs.append(p)
        calques = []
        for i, p in enumerate(ptrs):
            w, h = self._u32(p), self._u32(p + 4)
            nom, q = self._chaine(p + 12)
            lp, q = self._props(q)
            ox, oy = struct.unpack(">ii", lp[PROP_DECALAGE][0]) if PROP_DECALAGE in lp else (0, 0)
            visible = bool(self._u32_de(lp[PROP_VISIBLE][0])) if PROP_VISIBLE in lp else True
            opacite = (self._u32_de(lp[PROP_OPACITE][0]) / 255.0) if PROP_OPACITE in lp else 1.0
            chemin = struct.unpack(">%dI" % (len(lp[PROP_CHEMIN][0]) // 4), lp[PROP_CHEMIN][0]) if PROP_CHEMIN in lp else ()
            par = _parasites(lp[PROP_PARASITES][0]) if PROP_PARASITES in lp else {}
            texte = par.get("gimp-text-layer")
            segs = _segments(texte) if texte else None
            hp, _ = self._ptr(q)
            calques.append(Calque(i, nom, ox, oy, w, h, visible, opacite, PROP_GROUPE in lp, chemin, segments=segs, _hier=hp))
        # GIMP n'écrit pas le chemin des calques de premier niveau : leur rang parmi eux (dans l'ordre du fichier) en tient lieu
        rang = 0
        for c in calques:
            if not c.chemin:
                c.chemin = (rang,)
                rang += 1
        noms = {c.chemin: c for c in calques if c.groupe}
        for c in calques:
            anc, ok = [], c.visible
            for k in range(1, len(c.chemin)):
                g = noms.get(c.chemin[:k])
                if g is not None:
                    anc.append(g.nom)
                    ok = ok and g.visible
            c.parents, c.visible_effectif = tuple(anc), ok
        self.calques = calques

    def _u32_de(self, d):
        return struct.unpack(">I", d[:4])[0]

    # ---------------------------------------------------------------- pixels
    def pixels(self, c: Calque):
        """(largeur, hauteur, octets RGBA) du calque, ou None s'il est vide (groupe, calque sans pixels). 8 bits par canal.
        Le décodage est mis en cache (les règles de reconnaissance relisent plusieurs fois le même calque) ; le cache est borné en mémoire."""
        if c.groupe or c._hier == 0 or c.w == 0 or c.h == 0:
            return None
        cle = id(c)
        if cle in self._cache_px:
            self._cache_px.move_to_end(cle)
            return self._cache_px[cle]
        res = self._decoder(c)
        self._cache_px[cle] = res
        self._cache_octets += len(res[2])
        while self._cache_octets > CACHE_MAX_OCTETS and len(self._cache_px) > 1:
            _, vieux = self._cache_px.popitem(last=False)
            self._cache_octets -= len(vieux[2])
        return res

    def _decoder(self, c: Calque):
        if self.compression not in (0, 1):
            raise XcfError("Compression des pixels non prise en charge (seules « aucune » et « RLE » le sont).")
        if self.precision is not None and self.precision not in (0, 100, 150):
            raise XcfError("Seules les images 8 bits par canal sont prises en charge.")
        hp = c._hier
        w, h, bpp = self._u32(hp), self._u32(hp + 4), self._u32(hp + 8)
        if w * h > MAX_PIXELS_CALQUE or not 1 <= bpp <= 4:                  # dimensions de l'en-tête absurdes : pas d'allocation géante
            raise XcfError(f"Calque de dimensions inattendues ({w}×{h}, {bpp} octets par pixel).")
        niveau, _ = self._ptr(hp + 12)
        o = niveau + 8
        tuiles = []
        while True:
            t, sz = self._ptr(o)
            o += sz
            if t == 0:
                break
            tuiles.append(t)
        tx = (w + 63) // 64
        buf = bytearray(w * h * bpp)
        for i, t in enumerate(tuiles):
            x0, y0 = (i % tx) * 64, (i // tx) * 64
            tw, th = min(64, w - x0), min(64, h - y0)
            if self.compression == 1:                       # RLE : un plan par canal
                o, plans = t, []
                for _ in range(bpp):
                    pl, o = _rle(self._b, o, tw * th)
                    plans.append(pl)
                for yy in range(th):
                    for ch in range(bpp):
                        base = ((y0 + yy) * w + x0) * bpp + ch
                        buf[base:base + tw * bpp:bpp] = plans[ch][yy * tw:(yy + 1) * tw]
            else:                                           # sans compression : pixels entrelacés
                for yy in range(th):
                    d0 = t + yy * tw * bpp
                    base = ((y0 + yy) * w + x0) * bpp
                    buf[base:base + tw * bpp] = self._b[d0:d0 + tw * bpp]
        if bpp == 4:
            rgba = bytes(buf)
        elif bpp == 3:
            rgba = bytearray(w * h * 4)
            for ch in range(3):
                rgba[ch::4] = buf[ch::3]
            rgba[3::4] = b"\xff" * (w * h)
            rgba = bytes(rgba)
        elif bpp in (1, 2):
            rgba = bytearray(w * h * 4)
            for ch in range(3):
                rgba[ch::4] = buf[0::bpp]
            rgba[3::4] = buf[1::2] if bpp == 2 else b"\xff" * (w * h)
            rgba = bytes(rgba)
        else:
            raise XcfError("Format de pixels non pris en charge.")
        if c.opacite < 1.0:
            a = bytearray(rgba)
            a[3::4] = bytes(int(v * c.opacite) for v in a[3::4])
            rgba = bytes(a)
        return w, h, rgba

    def calque(self, nom: str, parent: str | None = None, visible_seulement: bool = False):
        for c in self.calques:
            if c.nom == nom and (parent is None or parent in c.parents) and (c.visible_effectif or not visible_seulement):
                return c
        return None


def lire(chemin) -> Document:
    from pathlib import Path
    p = Path(chemin)
    try:
        return Document(p.read_bytes(), p.name)
    except OSError as exc:
        raise XcfError(f"Lecture impossible : {exc}")


# --------------------------------------------------------------------------- utilitaires internes
def _rle(d, o, n):
    out = bytearray()
    while len(out) < n:
        c = d[o]
        o += 1
        if c < 127:
            out += d[o:o + 1] * (c + 1)
            o += 1
        elif c == 127:
            ln, v = (d[o] << 8) | d[o + 1], d[o + 2]
            o += 3
            out += bytes([v]) * ln
        elif c == 128:
            ln = (d[o] << 8) | d[o + 1]
            o += 2
            out += d[o:o + ln]
            o += ln
        else:
            ln = 256 - c
            out += d[o:o + ln]
            o += ln
    return bytes(out[:n]), o


def _parasites(d):
    out, o = {}, 0
    while o + 4 <= len(d):
        n = struct.unpack_from(">I", d, o)[0]
        nom = d[o + 4:o + 4 + max(n - 1, 0)].decode("utf-8", "replace")
        o += 4 + n
        _, taille = struct.unpack_from(">II", d, o)
        o += 8
        out[nom] = d[o:o + taille]
        o += taille
    return out


def _extraire_markup(brut: bytes) -> str | None:
    """Premier élément `(markup "…")` du parasite de texte, chaîne déséchappée."""
    s = brut.decode("utf-8", "replace")
    i = s.find('(markup "')
    if i < 0:
        return None
    i += len('(markup "')
    out, n = [], len(s)
    while i < n:
        ch = s[i]
        if ch == "\\" and i + 1 < n:
            nxt = s[i + 1]
            out.append({"n": "\n", "t": "\t"}.get(nxt, nxt))
            i += 2
            continue
        if ch == '"':
            return "".join(out)
        out.append(ch)
        i += 1
    return None


_STYLES_POLICE = r"(?:Regular|Normal|Bold|Italic|Oblique|Light|Medium|Semi-?Bold|Condensed|\d+(?:\.\d+)?)"


def famille_police(nom: str | None) -> str | None:
    """« CasablancaAntique Regular 67 » -> « CasablancaAntique » (retire les mots de style et la taille en fin de nom)."""
    if not nom:
        return None
    n = nom.strip()
    while True:
        m = re.sub(r"[\s,-]+" + _STYLES_POLICE + r"$", "", n, flags=re.I)
        if m == n or not m:
            break
        n = m
    return n or None


def _table_polices(brut: bytes) -> dict[str, str]:
    """GIMP 3 : le markup ne donne que « font135 » ; le parasite porte la table `(markupfont "font135" (font … (family "X") …))`."""
    s = brut.decode("utf-8", "replace")
    out = {}
    for m in re.finditer(r'\(markupfont\s+"([^"]+)"\s*\(font(.*?)\)\s*\)', s, flags=re.S):
        fam = re.search(r'\(family\s+"([^"]*)"\)', m.group(2)) or re.search(r'\(fullname\s+"([^"]*)"\)', m.group(2))
        if fam:
            out[m.group(1)] = fam.group(1)
    return out


def _police_du_calque(brut: bytes) -> str | None:
    """Police définie pour tout le calque (attribut `(font "GimpFont" … (family "X") …)` du parasite, hors table `markupfont`), utilisée
    par les passages du texte qui n'ont pas de police propre."""
    s = brut.decode("utf-8", "replace")
    s = re.sub(r'\(markupfont\s+"[^"]+"\s*\(font.*?\)\s*\)', "", s, flags=re.S)
    m = re.search(r'\(font\s+"GimpFont"(.*?)\)\s*\(font-size', s, flags=re.S) or re.search(r'\(font\s+"GimpFont"(.*?\(family\s+"[^"]*"\))', s, flags=re.S)
    if not m:
        return None
    fam = re.search(r'\(family\s+"([^"]*)"\)', m.group(1)) or re.search(r'\(fullname\s+"([^"]*)"\)', m.group(1))
    return fam.group(1) if fam else None


def _segments(brut: bytes) -> list[Segment] | None:
    markup = _extraire_markup(brut)
    if markup is None:
        return None
    polices = _table_polices(brut)
    defaut = _police_du_calque(brut)
    try:
        racine = ET.fromstring(markup)
    except ET.ParseError:
        return [Segment(re.sub(r"<[^>]+>", "", markup))]
    segs: list[Segment] = []

    def parcourir(el, g, i, u, taille, couleur, police):
        if el.tag == "b":
            g = True
        elif el.tag == "i":
            i = True
        elif el.tag == "u":
            u = True
        elif el.tag == "span":
            if el.get("size"):
                try:
                    taille = int(el.get("size")) / 1024.0
                except ValueError:
                    pass
            couleur = el.get("foreground") or couleur
            f = el.get("font")
            police = (polices.get(f) or famille_police(f)) if f else police
        if el.text:
            segs.append(Segment(el.text, g, i, u, taille, couleur, police))
        for enfant in el:
            parcourir(enfant, g, i, u, taille, couleur, police)
            if enfant.tail:
                segs.append(Segment(enfant.tail, g, i, u, taille, couleur, police))

    parcourir(racine, False, False, False, None, None, defaut)
    return [s for s in segs if s.texte]


if __name__ == "__main__":
    import sys
    doc = lire(sys.argv[1])
    print(f"XCF v{doc.version} {doc.largeur}x{doc.hauteur}, {len(doc.calques)} calques")
    for c in doc.calques:
        print("  " * len(c.chemin), "[G]" if c.groupe else "", c.nom[:44], c.x, c.y, c.w, c.h, "V" if c.visible_effectif else "-",
              repr(c.texte[:60]) if c.est_texte else "")
