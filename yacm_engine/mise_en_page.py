"""Impression, lot 3 : mise en page des feuilles et écriture du PDF. Rien de propre à un jeu.

Trois formats :
  imprimeur   une carte (fond perdu compris) par page, en alternance recto / verso
  feuille     des cartes côte à côte sur une feuille (A4 par défaut) : une page de rectos, puis une page de versos *en miroir* pour que
              chaque verso tombe derrière son recto après retournement de la feuille
  plie        feuille imprimée sur une seule face, à plier puis coller : chaque carte est une *paire* verso + recto, le verso étant placé de l'autre côté
              d'une ligne de pli (marquée par deux petits traits dans la marge). Pli horizontal : verso au-dessus, tourné de 180° ; pli vertical :
              verso à gauche. Aucun alignement recto-verso à régler.
Les cartes d'une feuille sont jointives (leurs fonds perdus se touchent) ; les repères de coupe (tirets, croix ou traits d'angle, au choix) sont
posés dans le fond perdu, de la couleur (noir ou blanc) qui se voit dessus, sur les rectos, les versos ou les deux.
"""
from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QMarginsF, QRectF, QSizeF
from PySide6.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter

from .traits_page import prolonger_traits
from .peintre import fermer, proteger

POUCE_MM = 25.4
FORMATS_PAGE = {"A3": (297, 420), "A4": (210, 297), "A5": (148, 210), "Lettre": (215.9, 279.4), "Légal": (215.9, 355.6)}
SENS_PLI = ("horizontal", "vertical")   # ligne de pli entre le verso et le recto : horizontale (verso au-dessus, tourné de 180°) ou verticale (verso à gauche)
AXES = ("vertical", "horizontal")        # axe autour duquel on retourne la feuille : colonnes en miroir (vertical) ou lignes en miroir (horizontal)


def axe_depuis_bord(orientation: str, bord: str) -> str:
    """Axe de retournement d'une feuille en `orientation` ("portrait" | "paysage") retournée par son `bord` ("long" | "court")."""
    horizontal = (orientation == "paysage") == (bord == "long")
    return "horizontal" if horizontal else "vertical"


def grille(page_mm, total_mm, marge_mm: float, orientation: str = "auto") -> dict:
    """Cartes (fond perdu compris, `total_mm`) rangées sur une page. `orientation` : "auto" (celle qui en place le plus), "portrait", "paysage".
    Renvoie page_mm (dans l'orientation retenue), orientation, colonnes, lignes, origine_mm (grille centrée), nombre."""
    def calc(w, h):
        c, r = int((w - 2 * marge_mm + 1e-6) // total_mm[0]), int((h - 2 * marge_mm + 1e-6) // total_mm[1])
        return max(c, 0), max(r, 0)
    a, b = sorted(page_mm)
    options = {"portrait": (a, b), "paysage": (b, a)}
    if orientation == "auto":
        choix = max(options, key=lambda o: (calc(*options[o])[0] * calc(*options[o])[1], o == "portrait"))
    else:
        choix = orientation
    w, h = options[choix]
    c, r = calc(w, h)
    return {"page_mm": (w, h), "orientation": choix, "colonnes": c, "lignes": r, "nombre": c * r,
            "origine_mm": ((w - c * total_mm[0]) / 2, (h - r * total_mm[1]) / 2)}


def position_verso(i: int, g: dict, axe: str) -> int:
    """Case, sur la page de versos, du verso de la carte placée à la case `i` (rangée ligne par ligne) de la page de rectos."""
    r, c = divmod(i, g["colonnes"])
    return (r * g["colonnes"] + (g["colonnes"] - 1 - c)) if axe == "vertical" else ((g["lignes"] - 1 - r) * g["colonnes"] + c)


def _luminance(c: QColor) -> float:
    return 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()


MODES_REPERES = ("tirets", "croix", "coins")     # pointillé tout autour · croix sur chaque angle de coupe · traits courts prolongeant la coupe à chaque angle
FACES_REPERES = ("verso", "recto", "les_deux")


def faces_effectives(faces: str, pages: list[dict]) -> str:
    """Faces qui reçoivent réellement les repères : « verso » sans aucun verso à imprimer (pas de dos) retombe sur le recto, sinon rien ne s'afficherait."""
    if faces == "verso" and not any(pg["cote"] == "verso" for pg in pages):
        return "recto"
    return faces


def reperes_de_coupe(img: QImage, fond_px, ppm, decalage_mm: float = 0.4, tiret_mm: float = 1.0, epaisseur_mm: float = 0.15, mode: str = "tirets") -> QImage:
    """Copie de `img` (carte + fond perdu) avec des repères de coupe ; chaque trait est noir ou blanc selon le fond sur lequel il tombe.
    `mode` : « tirets » (rectangle de tirets juste à l'extérieur de la ligne de coupe), « croix » (petite croix centrée sur chacun des 4 angles de
    coupe : on coupe au centre, les bras suivent les lignes de coupe), « coins » (deux traits par angle, dans le fond perdu, dans le prolongement
    de la coupe). Sans effet si le fond perdu est trop mince pour les contenir."""
    bx, by = fond_px
    dx, dy = round(decalage_mm * ppm[0]), round(decalage_mm * ppm[1])
    ep = max(1, round(epaisseur_mm * ppm[0]))
    if mode not in MODES_REPERES:
        mode = "tirets"
    if min(bx, by) < dx + ep + 1:
        return img
    out = img.convertToFormat(QImage.Format_RGB32)
    p = QPainter(out)
    w, h = out.width(), out.height()
    t = max(2, round(tiret_mm * ppm[0]))

    def trait(xa, ya, xb, yb):
        """Rectangle plein [xa, xb[ × [ya, yb[ ; chaque petit tronçon prend la couleur (noir ou blanc) qui se voit sur le fond à cet endroit."""
        xa, xb, ya, yb = min(xa, xb), max(xa, xb), min(ya, yb), max(ya, yb)
        xb, yb = max(xb, xa + ep), max(yb, ya + ep)
        pas = max(2, t // 3)
        horizontal = (xb - xa) >= (yb - ya)
        a = xa if horizontal else ya
        fin = xb if horizontal else yb
        while a < fin:
            b = min(a + pas, fin)
            r = (a, ya, b, yb) if horizontal else (xa, a, xb, b)
            cx, cy = min(max((r[0] + r[2]) // 2, 0), w - 1), min(max((r[1] + r[3]) // 2, 0), h - 1)
            coul = QColor("#ffffff") if _luminance(out.pixelColor(cx, cy)) < 128 else QColor("#000000")
            p.fillRect(QRectF(r[0], r[1], r[2] - r[0], r[3] - r[1]), coul)
            a = b

    if mode == "tirets":
        x0, y0, x1, y1 = bx - dx, by - dy, w - bx + dx, h - by + dy
        x = x0
        while x < x1:
            trait(x, y0 - ep, min(x + t, x1), y0); trait(x, y1, min(x + t, x1), y1 + ep)
            x += 2 * t
        y = y0
        while y < y1:
            trait(x0 - ep, y, x0, min(y + t, y1)); trait(x1, y, x1 + ep, min(y + t, y1))
            y += 2 * t
    elif mode == "croix":
        bras = max(t, round(1.5 * ppm[0]))
        for sx, cx in ((-1, bx), (1, w - bx)):
            for sy, cy in ((-1, by), (1, h - by)):                                          # angles de coupe ; les traits restent du côté fond perdu de la ligne
                ya, xa = (cy - ep, cy) if sy < 0 else (cy, cy + ep), (cx - ep, cx) if sx < 0 else (cx, cx + ep)
                trait(cx - bras, ya[0], cx + bras, ya[1])
                trait(xa[0], cy - bras, xa[1], cy + bras)
    else:
        long = max(t, min(bx - dx, by - dy, round(3 * ppm[0])))
        for sx, cx in ((-1, bx), (1, w - bx)):
            for sy, cy in ((-1, by), (1, h - by)):
                xa = cx + sx * dx                                                          # départ juste à l'extérieur de l'angle
                ya = cy + sy * dy
                trait(xa, cy - ep // 2, xa + sx * long, cy - ep // 2 + ep)                 # prolonge la coupe horizontale
                trait(cx - ep // 2, ya, cx - ep // 2 + ep, ya + sy * long)                 # prolonge la coupe verticale
    p.end()
    return out


CACHE_OCTETS = 600_000_000      # mémoire visée pour les cartes gardées en cache lors de l'écriture du PDF


class Cache:
    """Petit cache d'images : une carte en plusieurs exemplaires n'est rendue qu'une fois, sans garder toute la série en mémoire."""
    def __init__(self, rendre, taille=12):
        self.rendre, self.taille, self.d = rendre, taille, OrderedDict()

    def __call__(self, cle):
        if cle in self.d:
            self.d.move_to_end(cle)
            return self.d[cle]
        v = self.d[cle] = self.rendre(cle)
        while len(self.d) > self.taille:
            self.d.popitem(last=False)
        return v


def pages(items: list[tuple], format: str, g: dict | None = None, axe: str = "vertical") -> list[dict]:
    """Plan des pages sans rien dessiner. `items` = [(clé_recto, clé_verso ou None)].
    Chaque page : {"cote": "recto"|"verso", "cases": [(clé, numéro_de_case)]}, `g` = grille (format "feuille")."""
    avec_dos = any(v is not None for _, v in items)
    out = []
    if format == "imprimeur":
        for r, v in items:
            out.append({"cote": "recto", "cases": [(r, 0)]})
            if avec_dos:
                out.append({"cote": "verso", "cases": [(v, 0)] if v is not None else []})
        return out
    n = max(1, g["nombre"])
    if format == "plie":                                  # une seule page par lot : chaque case est une paire (verso, recto) autour de la ligne de pli
        for k in range(0, len(items), n):
            cases = []
            for i, (r, v) in enumerate(items[k:k + n]):
                cases.append((r, i, "recto"))
                if v is not None:
                    cases.append((v, i, "verso"))
            out.append({"cote": "plie", "cases": cases})
        return out
    for k in range(0, len(items), n):
        lot = items[k:k + n]
        out.append({"cote": "recto", "cases": [(r, i) for i, (r, _) in enumerate(lot)]})
        if any(v is not None for _, v in lot):
            out.append({"cote": "verso", "cases": [(v, position_verso(i, g, axe)) for i, (_, v) in enumerate(lot) if v is not None]})
    return out


def cellule_plie(total_mm, pli: str, ecart_mm: float) -> tuple[float, float]:
    """Taille d'une paire pliée (verso + recto, fonds perdus compris, plus l'écart au pli) pour un pli horizontal ou vertical."""
    tw, th = total_mm
    return (tw, 2 * th + ecart_mm) if pli == "horizontal" else (2 * tw + ecart_mm, th)


def mise_en_forme(items, plan_carte: dict, format: str, page_mm, marge_mm, orientation, axe, pli: str = "horizontal", ecart_pli_mm: float = 0.0) -> tuple[dict, list[dict]]:
    """Grille et plan des pages pour une série. Lève ValueError si la carte ne tient pas sur la page.
    `pli` et `ecart_pli_mm` ne servent qu'au format « plie » (la grille y est une grille de paires)."""
    tw, th = plan_carte["total_mm"]
    if format == "plie":
        pli = pli if pli in SENS_PLI else "horizontal"
        ecart = max(0.0, float(ecart_pli_mm or 0.0))
        g = grille(page_mm, cellule_plie((tw, th), pli, ecart), marge_mm, orientation)
        if g["nombre"] < 1:
            raise ValueError("La carte pliée (verso et recto, fond perdu compris) ne tient pas sur la page avec cette marge.")
        g.update(pli=pli, ecart_pli_mm=ecart, format="plie")
        return g, pages(items, format, g, axe)
    if format == "imprimeur":
        g = {"page_mm": (tw, th), "orientation": "portrait" if th >= tw else "paysage", "colonnes": 1, "lignes": 1, "nombre": 1, "origine_mm": (0, 0)}
    else:
        g = grille(page_mm, (tw, th), marge_mm, orientation)
        if g["nombre"] < 1:
            raise ValueError("La carte (fond perdu compris) ne tient pas sur la page avec cette marge.")
    return g, pages(items, format, g, axe)


def dessiner_page(p: QPainter, pg: dict, g: dict, plan_carte: dict, rendu, reperes: bool, calage_mm=(0.0, 0.0), mode_reperes: str = "tirets", faces_reperes: str = "recto") -> None:
    """Dessine une page (plan issu de `pages`) avec `p`, dont l'unité est le pixel de `plan_carte["dpi"]`."""
    px = plan_carte["dpi"] / POUCE_MM
    tw, th = plan_carte["total_mm"]
    p.fillRect(QRectF(0, 0, g["page_mm"][0] * px, g["page_mm"][1] * px), QColor("#ffffff"))
    if pg["cote"] == "plie":
        _dessiner_plie(p, pg, g, plan_carte, rendu, reperes, mode_reperes)
        return
    for cle, case in pg["cases"]:
        img = rendu(cle)
        if reperes and (faces_reperes == "les_deux" or faces_reperes == pg["cote"]):
            img = reperes_de_coupe(img, plan_carte["fond"], plan_carte["ppm"], mode=mode_reperes)
        r, c = divmod(case, g["colonnes"])
        x = g["origine_mm"][0] + c * tw
        y = g["origine_mm"][1] + r * th
        if pg["cote"] == "verso":
            x, y = x + calage_mm[0], y + calage_mm[1]
        p.drawImage(QRectF(x * px, y * px, tw * px, th * px), img)
    prolonger_traits(p, pg, g, plan_carte, calage_mm, reperes, faces_reperes)


def _dessiner_plie(p: QPainter, pg: dict, g: dict, plan_carte: dict, rendu, reperes: bool, mode_reperes: str) -> None:
    """Page d'un format « plie » : paires verso + recto de part et d'autre de la ligne de pli, et deux petits traits de pli dans la marge."""
    px = plan_carte["dpi"] / POUCE_MM
    tw, th = plan_carte["total_mm"]
    ec, hor = g["ecart_pli_mm"], g["pli"] == "horizontal"
    cw, ch = cellule_plie((tw, th), g["pli"], ec)
    ox, oy = g["origine_mm"]
    for cle, case, moitie in pg["cases"]:
        img = rendu(cle)
        if reperes:
            img = reperes_de_coupe(img, plan_carte["fond"], plan_carte["ppm"], mode=mode_reperes)
        r, c = divmod(case, g["colonnes"])
        x, y = ox + c * cw, oy + r * ch
        if moitie == "recto":                              # le verso occupe la première moitié (haut ou gauche), le recto la seconde
            x, y = (x, y + th + ec) if hor else (x + tw + ec, y)
        rect = QRectF(x * px, y * px, tw * px, th * px)
        if hor and moitie == "verso":                      # une fois la feuille pliée, le verso se lit à l'endroit : il est donc tourné de 180° sur la feuille
            p.save()
            p.translate(rect.center())
            p.rotate(180)
            p.drawImage(QRectF(-rect.width() / 2, -rect.height() / 2, rect.width(), rect.height()), img)
            p.restore()
        else:
            p.drawImage(rect, img)
    # traits de pli : dans la marge, de chaque côté de la grille, au niveau de chaque ligne de pli
    jeu, ep = 1.0, 0.2
    cases = {c for _, c, _ in pg["cases"]}
    lignes = max(cases) // g["colonnes"] + 1 if cases else 0
    colonnes = min(g["colonnes"], len(cases)) if lignes == 1 else g["colonnes"]
    noir = QColor("#000000")
    if hor:
        longueur = min(4.0, ox - jeu - 0.5)
        if longueur >= 1.0:
            for r in range(lignes):
                y = oy + r * ch + th + ec / 2
                for xa in (ox - jeu - longueur, ox + colonnes * cw + jeu):
                    p.fillRect(round(xa * px), round(y * px), round(longueur * px), max(1, round(ep * px)), noir)
    else:
        longueur = min(4.0, oy - jeu - 0.5)
        if longueur >= 1.0:
            for c in range(colonnes):
                x = ox + c * cw + tw + ec / 2
                for ya in (oy - jeu - longueur, oy + lignes * ch + jeu):
                    p.fillRect(round(x * px), round(ya * px), max(1, round(ep * px)), round(longueur * px), noir)


def _ecrivain_pdf(chemin, dpi, g: dict) -> QPdfWriter:
    """Le PDF : résolution, version, titre et page (taille de `g['page_mm']`, portrait ou paysage, sans marge)."""
    w = QPdfWriter(str(chemin))
    w.setResolution(int(dpi))
    w.setPdfVersion(QPdfWriter.PdfVersion_1_6)
    w.setTitle("YACM — impression")
    pw, ph = g["page_mm"]
    w.setPageLayout(QPageLayout(QPageSize(QSizeF(min(pw, ph), max(pw, ph)), QPageSize.Millimeter), QPageLayout.Portrait if ph >= pw else QPageLayout.Landscape,
                                QMarginsF(0, 0, 0, 0)))
    return w


def ecrire_pdf(chemin, items: list[tuple], image, plan_carte: dict, format: str = "feuille", page_mm=(210, 297), marge_mm: float = 5,
               orientation: str = "auto", axe: str = "vertical", calage_mm=(0.0, 0.0), reperes: bool | None = None, progres=None,
               mode_reperes: str = "tirets", faces_reperes: str = "recto", pli: str = "horizontal", ecart_pli_mm: float = 0.0) -> dict:
    """Écrit le PDF. `image(clé)` rend une carte prête à imprimer (fond perdu compris, dimensions de `plan_carte` = résultat de impression.plan).
    `reperes` : None = selon le format (non pour « imprimeur », oui pour « feuille »). `mode_reperes` : tirets, croix ou coins ; `faces_reperes` : verso, recto ou les_deux.
    Renvoie un résumé : nombre de pages, de cartes par feuille, orientation."""
    dpi = plan_carte["dpi"]
    reperes = (format in ("feuille", "plie")) if reperes is None else reperes
    g, plan_pages = mise_en_forme(items, plan_carte, format, page_mm, marge_mm, orientation, axe, pli, ecart_pli_mm)
    rendu = Cache(image, taille_cache(plan_carte))
    w = _ecrivain_pdf(chemin, dpi, g)
    p = QPainter(w)
    try:                                                  # peintre toujours terminé (carte illisible, export annulé : sinon Qt plante)
        for n, pg in enumerate(plan_pages):
            if n:
                w.newPage()
            dessiner_page(p, pg, g, plan_carte, rendu, reperes, calage_mm, mode_reperes, faces_effectives(faces_reperes, plan_pages))
            if progres:
                progres(n + 1, len(plan_pages))
    finally:
        fermer(p)
    return {"pages": len(plan_pages), "par_feuille": g["nombre"], "orientation": g["orientation"], "page_mm": g["page_mm"]}


def taille_cache(plan_carte: dict) -> int:
    """Nombre de cartes gardées en mémoire : moins à haute résolution."""
    octets = plan_carte["total"][0] * plan_carte["total"][1] * 4 or 1
    return max(2, min(12, CACHE_OCTETS // octets))


def apercu_page(pg: dict, g: dict, plan_carte: dict, image, reperes: bool, calage_mm=(0.0, 0.0), mode_reperes: str = "tirets", faces_reperes: str = "recto") -> QImage:
    """Image d'une page (aperçu) : `plan_carte` est calculé à la résolution d'aperçu, `image` rend les cartes à cette résolution."""
    px = plan_carte["dpi"] / POUCE_MM
    out = QImage(max(1, round(g["page_mm"][0] * px)), max(1, round(g["page_mm"][1] * px)), QImage.Format_RGB32)
    p = QPainter(out)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    proteger(p, dessiner_page, p, pg, g, plan_carte, image, reperes, calage_mm, mode_reperes, faces_reperes)
    return out
