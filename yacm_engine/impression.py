"""Impression : tailles physiques et fond perdu.

Rien de propre à un jeu ici : un pack déclare dans pack.json `"export": {"impression": {"taille_mm": [l, h], "fond_perdu_mm": n, "dpi": n}}`
(tout est facultatif) ; l'utilisateur peut tout modifier au moment de l'export.
Bord blanc : `"bord_blanc_mm": n` (0 = aucun), `"coins": "simple" | "arrondi"`, `"rayon_coin_mm": n`. Le bord est ajouté à l'export, jamais pris sur le visuel :
le visuel garde ses proportions et entre dans la carte coupée moins le bord ; c'est le bord qui s'ajuste (plus épais sur l'axe où il reste de la place).
Bord manuel : `"bord_blanc_mm": [gauche, haut, droite, bas]` règle chaque côté ; le visuel est alors étiré dans le cadre restant (la déformation est signalée).
`"visuel_rayon_mm": n` arrondit les angles du visuel lui-même (le blanc apparaît derrière), avant le bord ; 0 = angles droits.
Coins « arrondi » : un petit arc fin est tracé à chaque coin (guide pour la pince à arrondir) ; la carte reste découpée en rectangle.

Vocabulaire : la *carte coupée* (taille finale, `taille_mm`) est entourée du *fond perdu* (`fond_perdu_mm`), que la coupe retire. Le fond perdu est
d'une seule couleur, calculée depuis les bords haut et bas de la carte rendue (`uni`, défaut) ou imposée (`couleur`).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from . import section_export
from .i18n import tr

MODES = ("uni", "couleur")
POUCE_MM = 25.4
DPI_DEFAUT = 300
DPI_MIN, DPI_MAX = 72, 2400     # bornes de la résolution de sortie (au-delà, une carte pèse des centaines de Mo en mémoire)
PIXELS_MAX = 120_000_000        # taille maximale d'une carte rendue (fond perdu compris), en pixels
FOND_PERDU_MM_DEFAUT = 3.0
COINS = ("simple", "arrondi")
RAYON_COIN_MM_DEFAUT = 3.5


def _positif(v) -> bool:
    """Nombre fini strictement positif (JSON accepte `Infinity` et `NaN` : ils ne sont jamais des réglages valables)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0


def _positif_ou_nul(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0


def borner_dpi(v, defaut: int = DPI_DEFAUT) -> int:
    """Résolution utilisable : entier entre DPI_MIN et DPI_MAX ; valeur absente ou invalide = `defaut`."""
    return max(DPI_MIN, min(DPI_MAX, int(v))) if _positif(v) else defaut


def parametres(pack, format_px=None) -> dict:
    """Réglages d'impression d'un pack : `taille_mm` (carte coupée), `fond_perdu_mm`, `dpi`. Valeurs absentes ou invalides : défauts neutres
    (la taille retombe sur celle du format du pack à la résolution par défaut)."""
    brut = section_export.section(pack, "impression") or {}
    brut = brut if isinstance(brut, dict) else {}
    taille = brut.get("taille_mm")
    if not (isinstance(taille, (list, tuple)) and len(taille) == 2 and all(_positif(v) for v in taille)):
        W, H = format_px or getattr(pack, "format", None) or (800, 800)
        taille = [round(W * POUCE_MM / DPI_DEFAUT, 1), round(H * POUCE_MM / DPI_DEFAUT, 1)]
    return {"taille_mm": [float(taille[0]), float(taille[1])],
            "fond_perdu_mm": float(brut["fond_perdu_mm"]) if _positif_ou_nul(brut.get("fond_perdu_mm"))
            else FOND_PERDU_MM_DEFAUT,
            "dpi": borner_dpi(brut.get("dpi")),
            "bord_blanc_mm": (list(_cotes(brut.get("bord_blanc_mm"))) if _cotes(brut.get("bord_blanc_mm")) else
                              float(brut["bord_blanc_mm"]) if _positif(brut.get("bord_blanc_mm")) else 0.0),
            "visuel_rayon_mm": float(brut["visuel_rayon_mm"]) if _positif(brut.get("visuel_rayon_mm")) else 0.0,
            "coins": brut["coins"] if brut.get("coins") in COINS else "simple",
            "rayon_coin_mm": float(brut["rayon_coin_mm"]) if _positif(brut.get("rayon_coin_mm")) else RAYON_COIN_MM_DEFAUT,
            "reperes_mode": brut["reperes_mode"] if brut.get("reperes_mode") in ("tirets", "croix", "coins") else "tirets",
            "reperes_faces": brut["reperes_faces"] if brut.get("reperes_faces") in ("verso", "recto", "les_deux") else "verso"}


def _cotes(bord_mm):
    """Bord manuel (gauche, haut, droite, bas) en mm si `bord_mm` est une suite de 4 nombres positifs ou nuls, sinon None."""
    if isinstance(bord_mm, (list, tuple)) and len(bord_mm) == 4 and all(_positif_ou_nul(v) for v in bord_mm):
        return tuple(float(v) for v in bord_mm)
    return None


def _verifier_positifs(*valeurs) -> None:
    if not all(_positif(v) for v in valeurs):
        raise ValueError(tr("format de carte, taille et résolution doivent être des nombres positifs"))


def plan(card_px, taille_mm, fond_perdu_mm, dpi, bord_mm=0.0) -> dict:
    """Dimensions d'une carte à imprimer, sans rien dessiner. `card_px` = format du pack (px), `taille_mm` = carte coupée.
    `bord_mm` : un nombre (bord automatique : le visuel garde ses proportions, le bord s'ajuste) ou [gauche, haut, droite, bas] (bord manuel).
    Renvoie : `ppm` (px/mm en x, y), `coupe` (px de la carte coupée), `fond` (px de fond perdu en x, y), `total` (px avec fond perdu),
    `total_mm`, `visuel` (x, y, l, h en px dans la carte coupée : le visuel, entouré du bord blanc), `bords_mm` (bord réel gauche, haut, droite, bas),
    `deformation` (écart de proportions du visuel en %, toujours 0 en bord automatique)."""
    W, H = card_px
    tw, th = taille_mm
    _verifier_positifs(W, H, tw, th, dpi)
    cw, ch = max(1, round(tw * dpi / POUCE_MM)), max(1, round(th * dpi / POUCE_MM))
    px, py = cw / tw, ch / th
    bx, by = round(fond_perdu_mm * px), round(fond_perdu_mm * py)
    cotes = _cotes(bord_mm)
    nombre = bord_mm if isinstance(bord_mm, (int, float)) and not isinstance(bord_mm, bool) else 0.0
    if cotes is not None and cotes[0] + cotes[2] < tw and cotes[1] + cotes[3] < th and any(cotes):
        g, h_, d, b = cotes
        x, y = round(g * px), round(h_ * py)
        vw, vh = max(1, round((tw - g - d) * px)), max(1, round((th - h_ - b) * py))
        visuel, defo = (x, y, vw, vh), round(((vw / vh) / (W / H) - 1) * 100, 2)
    elif nombre and nombre > 0 and tw > 2 * nombre and th > 2 * nombre:
        e = min((tw - 2 * nombre) / W, (th - 2 * nombre) / H)                  # mm par pixel du visuel : il entre en entier, proportions gardées
        vw, vh = max(1, round(W * e * px)), max(1, round(H * e * py))
        visuel, defo = ((cw - vw) // 2, (ch - vh) // 2, vw, vh), 0.0
    else:
        visuel, defo = (0, 0, cw, ch), round(((cw / ch) / (W / H) - 1) * 100, 2)
    x, y, vw, vh = visuel
    bords = (x / px, y / py, (cw - x - vw) / px, (ch - y - vh) / py)
    return {"ppm": (px, py), "coupe": (cw, ch), "fond": (bx, by), "total": (cw + 2 * bx, ch + 2 * by),
            "total_mm": (tw + 2 * fond_perdu_mm, th + 2 * fond_perdu_mm), "dpi": dpi, "visuel": visuel, "bords_mm": bords, "deformation": defo}


def habiller(visuel: QImage, pl: dict, coins: str = "simple", rayon_mm: float = RAYON_COIN_MM_DEFAUT, visuel_rayon_mm: float = 0.0) -> QImage:
    """Carte coupée (taille `pl["coupe"]`) : le visuel posé dans son cadre `pl["visuel"]`, bord blanc autour. Sans bord, c'est le visuel seul.
    `coins` = « arrondi » : arc fin à chaque coin, repère pour la pince à arrondir. `visuel_rayon_mm` > 0 : angles du visuel arrondis (blanc derrière)."""
    cw, ch = pl["coupe"]
    x, y, w, h = pl["visuel"]
    v = _plat(visuel)
    if (v.width(), v.height()) != (w, h):
        v = v.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    arrondi = visuel_rayon_mm and visuel_rayon_mm > 0
    if (x, y, w, h) == (0, 0, cw, ch) and coins != "arrondi" and not arrondi:
        return v
    out = QImage(cw, ch, QImage.Format_RGB32)
    out.fill(QColor("#ffffff"))
    p = QPainter(out)
    if arrondi:
        from PySide6.QtGui import QPainterPath
        px, py = pl["ppm"]
        chemin = QPainterPath()
        chemin.addRoundedRect(QRectF(x, y, w, h), min(visuel_rayon_mm * px, w / 2), min(visuel_rayon_mm * py, h / 2))
        p.setRenderHint(QPainter.Antialiasing)
        p.setClipPath(chemin)
        p.drawImage(x, y, v)
        p.setClipping(False)
    else:
        p.drawImage(x, y, v)
    if coins == "arrondi":
        from PySide6.QtGui import QPen
        px, py = pl["ppm"]
        rx, ry = rayon_mm * px, rayon_mm * py
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#7a7a7a"), max(1.0, 0.2 * px)))
        p.setBrush(Qt.NoBrush)
        for cx, cy, a0 in ((0, 0, 90), (cw, 0, 0), (cw, ch, 270), (0, ch, 180)):          # arc de 90° dont le centre est à un rayon du coin, vers l'intérieur
            ox = rx if cx == 0 else cw - rx
            oy = ry if cy == 0 else ch - ry
            p.drawArc(QRectF(ox - rx, oy - ry, 2 * rx, 2 * ry), a0 * 16, 90 * 16)
    p.end()
    return out


def _plat(img: QImage) -> QImage:
    """Image opaque : un éventuel fond transparent est posé sur du blanc (la couleur du papier)."""
    out = QImage(img.size(), QImage.Format_RGB32)
    out.fill(QColor("#ffffff"))
    p = QPainter(out)
    p.drawImage(0, 0, img)
    p.end()
    return out


def _mediane(valeurs: list[int]) -> int:
    s = sorted(valeurs)
    return s[len(s) // 2]


def _couleur_bord(img: QImage, cote: str) -> tuple[int, int, int]:
    """Couleur médiane d'un bord entier (fine bande) : ignore un médaillon ou un titre qui touche le bord."""
    w, h = img.width(), img.height()
    prof = max(1, round(min(w, h) / 200))
    cols = []
    for d in range(prof):
        for i in range(w):
            cols.append(img.pixel(i, d if cote == "haut" else h - 1 - d))
    return tuple(_mediane([(c >> sh) & 255 for c in cols]) for sh in (16, 8, 0))


def couleur_fond_perdu(img: QImage) -> tuple[int, int, int]:
    """Couleur unie du fond perdu : moyenne des couleurs médianes du bord haut et du bord bas."""
    carte = _plat(img)
    ht, bs = _couleur_bord(carte, "haut"), _couleur_bord(carte, "bas")
    return tuple((ht[c] + bs[c]) // 2 for c in range(3))


def fond_perdu(img: QImage, bx: int, by: int, mode: str = "uni", couleur: str | None = None) -> QImage:
    """`img` entourée de `bx` px (gauche, droite) et `by` px (haut, bas) de fond perdu, d'une seule couleur (jamais un prolongement de la carte)."""
    carte = _plat(img)
    if bx <= 0 and by <= 0:
        return carte
    out = QImage(carte.width() + 2 * bx, carte.height() + 2 * by, QImage.Format_RGB32)
    out.fill(QColor(couleur or "#000000") if mode == "couleur" else QColor(*couleur_fond_perdu(carte)))
    p = QPainter(out)
    p.drawImage(bx, by, carte)
    p.end()
    return out


def adapter_a_la_carte(img: QImage, taille) -> QImage:
    """Image de dos fournie telle quelle (PNG) amenée à la taille de la carte sans la déformer : mise à l'échelle pour couvrir, puis rognage centré."""
    W, H = taille
    if (img.width(), img.height()) == (W, H):
        return img
    s = max(W / img.width(), H / img.height())
    sc = img.scaled(max(W, round(img.width() * s)), max(H, round(img.height() * s)), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return sc.copy((sc.width() - W) // 2, (sc.height() - H) // 2, W, H)


def rendre_pour_impression(card: dict, pack, taille_mm=None, fond_perdu_mm=None, dpi=None, mode: str = "uni", couleur: str | None = None,
                           bord: dict | None = None):
    """Carte rendue à la résolution voulue, habillée de son bord blanc puis entourée de son fond perdu. Renvoie (image, plan).
    Réglages absents = ceux du pack. `bord` = {"mm" (nombre ou 4 côtés), "coins", "rayon_mm", "visuel_rayon_mm"} (absent : celui du pack)."""
    from .graph import render_card
    base = parametres(pack)
    taille_mm = taille_mm or base["taille_mm"]
    fp = base["fond_perdu_mm"] if fond_perdu_mm is None else fond_perdu_mm
    dpi = borner_dpi(dpi, base["dpi"])
    b = bord_effectif(base, bord)
    W, H = pack.format_of(card.get("type")) if card.get("type") in getattr(pack, "types", {}) else pack.format
    pl = plan((W, H), taille_mm, fp, dpi, b["mm"])
    verifier_taille(pl)
    img = render_card(card, pack, scale=pl["visuel"][2] / W)
    return fond_perdu(habiller(img, pl, b["coins"], b["rayon_mm"], b["visuel_rayon_mm"]), *pl["fond"], mode=mode, couleur=couleur), pl


def verifier_taille(pl: dict) -> None:
    """Refuse une carte qui, à cette résolution, pèserait trop en mémoire."""
    if pl["total"][0] * pl["total"][1] > PIXELS_MAX:
        raise ValueError(f"carte trop grande pour {pl['dpi']} dpi ({pl['total'][0]}×{pl['total'][1]} px) : baissez la résolution ou la taille")


def bord_effectif(base: dict, bord: dict | None) -> dict:
    """Bord blanc à appliquer : celui demandé, sinon celui du pack (`parametres`)."""
    bord = bord or {}
    return {"mm": bord.get("mm", base["bord_blanc_mm"]) or 0.0, "coins": bord.get("coins", base["coins"]),
            "rayon_mm": bord.get("rayon_mm", base["rayon_coin_mm"]), "visuel_rayon_mm": bord.get("visuel_rayon_mm", base["visuel_rayon_mm"]) or 0.0}
