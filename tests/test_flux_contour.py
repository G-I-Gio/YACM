"""Contournement d'une image par le texte : une image étroite par endroits (crochet, anneau) collée au bord droit ne doit pas faire sauter de lignes
(bug du 11/11 : « à droite c'est la panique »). Décision « image au milieu » prise sur la silhouette entière, pas ligne par ligne."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QRectF
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_engine.draw import ArtMask, layout_flow

W, H = 768, 1152
TEXTE = ("Au début de chaque Phase des Guerriers, vous pouvez jeter 1D6. De 2 à 6 la Force de votre guerrier bénéficie d'un bonus de +2 "
         "jusqu'à la fin du tour. Sur un 1, l'amulette explose, causant 1D6 blessures à votre guerrier, sans modificateurs d'Endurance ou d'armure. ") * 2
BLOCS = [{"paras": [[(TEXTE, False, False, False)]], "px": 34, "gap": 0}]
REGION = QRectF(14, 131, 740, 779)
MARGE = 8


def pendentif(x0: int, x1: int, y0=270, y1=600) -> ArtMask:
    """Silhouette : crochet étroit en haut, anneau large au milieu, base étroite en bas (x0..x1 = largeur de l'anneau)."""
    m = ArtMask(W, H)
    cx = (x0 + x1) // 2
    for y in range(y0, y1):
        t = (y - y0) / (y1 - y0)
        demi = (x1 - x0) / 2 * (0.12 if t < 0.2 else 1.0 if t < 0.85 else 0.4)
        m.rows[y] = (int(cx - demi), int(cx + demi))
    return m


def lignes(res):
    """{ordonnée de base: (x min, x max)} des lignes posées."""
    out = {}
    for p in res.items:
        out.setdefault(round(p.y), []).append(p.x)
    return {y: (min(xs), max(xs)) for y, xs in out.items()}


def verifier(masque, cote):
    res = layout_flow(BLOCS, "Garamond", REGION, masque, MARGE, 1.1)
    bases = sorted(lignes(res))
    pas = 34 * 1.1
    trous = [b - a for a, b in zip(bases, bases[1:]) if b - a > pas * 1.6]
    assert not trous, f"{cote} : lignes sautées (écarts {trous})"
    # aucune lettre ne chevauche la silhouette (marge comprise)
    for p in res.items:
        mn, mx = masque.extent(p.y - 34, p.y, 0)
        if mn is not None:
            assert not (p.x < mx and p.x + 1 > mn - 0) or p.x + 1 <= mn - MARGE + 1 or p.x >= mx + MARGE - 1, (cote, p.x, mn, mx)
    return res


# image collée à droite (cas du bug) et son miroir à gauche : texte continu, de l'autre côté de l'image
verifier(pendentif(342, 663), "droite")
verifier(pendentif(768 - 663, 768 - 342), "gauche")
# l'anneau du pendentif à droite : le texte revient bien à gauche (colonne) pendant tout l'anneau
res = layout_flow(BLOCS, "Garamond", REGION, pendentif(342, 663), MARGE, 1.1)
assert any(p.x < 342 and 400 < p.y < 560 for p in res.items), "du texte doit occuper la colonne de gauche à hauteur de l'anneau"

# image réellement au milieu : décision globale « au milieu », le texte ne coule d'aucun côté (les lignes sautent l'image)
milieu = pendentif(250, 520)
assert milieu.au_milieu(14, 754, MARGE) and not pendentif(342, 663).au_milieu(14, 754, MARGE)
res = layout_flow(BLOCS, "Garamond", REGION, milieu, MARGE, 1.1)
assert not any(270 < p.y < 600 for p in res.items), "image au milieu : aucune ligne à hauteur de l'image"
assert layout_flow(BLOCS, "Garamond", REGION, None, 0, 1.1).items
print("ok flux contour")

# grande image au milieu (épée de « Perce-cœur ») : passer dessous ne tient pas -> le texte coule à côté (côté le plus large), à une taille lisible
epee = ArtMask(W, H)
for y in range(131, 700):
    epee.rows[y] = (334, 604) if 440 < y < 520 else (400, 440)       # lame étroite, garde large
TEXTE_COURT = "Cette épée a la capacité de distordre le temps, guidant sa propre destinée pour le bénéfice de celui qui la manie. " \
              "Une fois par tour, tant que votre guerrier utilise cette épée, vous pouvez relancer une de ses attaques ratée."
bl = lambda px: [{"paras": [[(TEXTE_COURT, False, False, False)]], "px": px, "gap": 0}]
assert epee.au_milieu(14, 754, MARGE)
dessous = layout_flow(bl(40), "Garamond", REGION, epee, MARGE, 1.1)
cote = layout_flow(bl(40), "Garamond", REGION, epee, MARGE, 1.1, cote=True)
assert dessous.milieu and not cote.milieu and cote.fits and cote.bottom < dessous.bottom + 1
assert any(p.x < 334 for p in cote.items), "du texte à côté de l'image"
print("ok flux côté")

# de bout en bout (nœud flux_texte) : grande image au milieu -> texte à côté, nettement plus grand ; petite image (anneau) -> mode habituel conservé
import tempfile
from PySide6.QtGui import QImage, QPainter, QColor, QPolygonF
from PySide6.QtCore import QPointF, Qt
from yacm_app.workspace import Workspace
from yacm_engine import render_card
ws = Workspace(user=Path(tempfile.mkdtemp()))
res_dir = Path(tempfile.mkdtemp()); (res_dir / "images").mkdir()
img = QImage(300, 760, QImage.Format_ARGB32); img.fill(0)
pt = QPainter(img); pt.setPen(Qt.NoPen); pt.setBrush(QColor(200, 200, 210))
pt.drawPolygon(QPolygonF([QPointF(150, 0), QPointF(175, 60), QPointF(170, 460), QPointF(130, 460), QPointF(125, 60)]))
pt.setBrush(QColor(200, 150, 50)); pt.drawPolygon(QPolygonF([QPointF(0, 440), QPointF(150, 500), QPointF(300, 440), QPointF(200, 560), QPointF(100, 560)]))
pt.drawRect(130, 540, 40, 200); pt.end()
img.save(str(res_dir / "images" / "epee.png"))
img2 = QImage(280, 150, QImage.Format_ARGB32); img2.fill(0)
pt = QPainter(img2); pt.setBrush(QColor(180, 190, 220)); pt.setPen(Qt.NoPen); pt.drawEllipse(0, 20, 280, 110); pt.end()
img2.save(str(res_dir / "images" / "anneau.png"))
ws.pack.set_layers([res_dir] + list(ws.pack.layers))


def taille(fichier, x, y):
    c = ws.new_card("tresor_donjon")
    c["valeurs"]["flux.lore"] = "Cette épée a la capacité de distordre le temps, guidant sa propre destinée pour le bénéfice de celui qui la manie."
    c["valeurs"]["flux.regles"] = "Une fois par tour, tant que votre guerrier utilise cette épée, vous pouvez relancer une de ses attaques ratée."
    c["objets"] = [{"id": "o1", "kind": "image", "nom": "x", "fichier": fichier, "contour": True, "marge": 8, "verrou": False, "x": x, "y": y,
                    "echelle": 1.0, "rot": 0, "dessus": False, "visible": True}]
    _, rep = render_card(c, ws.pack, with_report=True)
    return rep.sizes["lore"], rep.warnings


avec = taille("epee.png", 330, 520)
# passer dessous ne tient à aucune taille (l'épée couvre toute la zone) : le texte coule à côté, lisible et sans débordement
assert avec[1] == [] and avec[0] >= 45, avec
# petite image au milieu (anneau) : le mode habituel (lignes dessous) tient largement, il est conservé (parité V3.6 : p4_compare, cas « objet_contour »)
anneau = taille("anneau.png", 384, 450)
assert anneau[1] == [] and anneau[0] >= 55, anneau
print("ok flux de bout en bout", avec[0], anneau[0])
