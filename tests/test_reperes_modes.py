"""Repères de coupe : trois formes (tirets, croix, traits d'angle) et choix des faces (verso, recto, les deux)."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine import mise_en_page as mp
from yacm_engine import impression as imp

pl = imp.plan((768, 1152), (63, 88), 3.0, 300, 4.5)
def fond(c):
    im = QImage(*[round(v) for v in pl["px"]] if "px" in pl else (pl["fond"][0] * 2 + 744, pl["fond"][1] * 2 + 1128), QImage.Format_RGB32); im.fill(QColor(c)); return im
base = fond("#f0e0b0")
bx, by = pl["fond"]; w, h = base.width(), base.height()
def sombres(img, x0, y0, x1, y1):
    img = img.copy()
    return sum(1 for y in range(y0, y1) for x in range(x0, x1) if img.pixelColor(x, y).red() < 100)

t = mp.reperes_de_coupe(base, pl["fond"], pl["ppm"], mode="tirets")
cr = mp.reperes_de_coupe(base, pl["fond"], pl["ppm"], mode="croix")
co = mp.reperes_de_coupe(base, pl["fond"], pl["ppm"], mode="coins")
assert t.pixelColor(w // 2, 5).red() > 200, "tirets : rien au bord extérieur"
# croix : centrée sur chaque angle de coupe, sur les quatre angles
for cx, cy in ((bx, by), (w - bx, by), (bx, h - by), (w - bx, h - by)):
    assert sombres(cr, cx - 15, cy - 15, cx + 15, cy + 15) > 20, (cx, cy)
assert sombres(cr, w // 2 - 20, by - 5, w // 2 + 20, by + 5) == 0, "croix : rien au milieu du bord"
# traits d'angle : dans le fond perdu, hors de la carte, aux quatre angles
assert sombres(co, 2, by - 3, bx - 3, by + 3) > 10 and sombres(co, bx - 3, 2, bx + 3, by - 3) > 10, "traits d'angle haut gauche"
assert sombres(co, bx + 40, by + 40, w - bx - 40, h - by - 40) == 0, "rien dans la carte"
inc = mp.reperes_de_coupe(base, pl["fond"], pl["ppm"], mode="inconnu")      # l'image reste référencée tant que ses octets sont lus
assert inc == t, "forme inconnue : tirets"

# faces : une planche de rectos et une de versos
g = mp.grille((210, 297), pl["total_mm"], 5)
pages = mp.pages([("a", "b")], "feuille", g, "vertical")
def dessine(faces, cote):
    pg = next(p for p in pages if p["cote"] == cote)
    px = pl["dpi"] / 25.4
    out = QImage(round(g["page_mm"][0] * px), round(g["page_mm"][1] * px), QImage.Format_RGB32); out.fill(QColor("#ffffff"))
    q = QPainter(out); mp.dessiner_page(q, pg, g, pl, lambda c: base, True, (0, 0), "croix", faces); q.end()
    return sombres(out, 0, 0, out.width(), out.height())
assert dessine("verso", "recto") == 0 and dessine("verso", "verso") > 0
assert dessine("recto", "recto") > 0 and dessine("recto", "verso") == 0
assert dessine("les_deux", "recto") > 0 and dessine("les_deux", "verso") > 0
assert mp.faces_effectives("verso", mp.pages([("a", None)], "imprimeur")) == "recto", "pas de dos : verso -> recto"
assert mp.faces_effectives("verso", pages) == "verso" and mp.faces_effectives("les_deux", mp.pages([("a", None)], "imprimeur")) == "les_deux"
print("ok reperes modes")
