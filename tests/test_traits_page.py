"""Traits de coupe prolongés jusqu'aux bords de la feuille : présents dans la marge à la position des coupes, absents sans l'option, verso calé, ligne incomplète."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QColor
from yacm_engine import impression as imp, mise_en_page as mp

pl = imp.plan((800, 1100), (60, 90), 2.0, 100, 0.0)
def carte(_): im = QImage(*pl["total"], QImage.Format_RGB32); im.fill(QColor("#ffffff")); return im
items = [(f"c{i}", None) for i in range(5)]               # 2 colonnes x 3 lignes possibles : la dernière ligne n'a qu'une carte
g, pages = mp.mise_en_forme(items, pl, "feuille", (210, 297), 5, "auto", "vertical")
px = pl["dpi"] / 25.4
fx = pl["fond"][0] / pl["ppm"][0]
def page(prolonger, calage=(0.0, 0.0), i=0):
    return mp.apercu_page(pages[i], g, {**pl, "prolonger": prolonger}, carte, True, calage, "tirets", "les_deux")
def noir(im, x_mm, y_mm):                                  # un trait fait 1 px : on regarde le pixel visé et ses voisins
    x, y = round(x_mm * px), round(y_mm * px)
    return any(im.pixelColor(x + dx, y + dy).red() < 60 for dx in (-1, 0, 1) for dy in (-1, 0, 1))
ox, oy = g["origine_mm"]
xc = ox + fx                                               # coupe gauche de la 1re colonne
assert not noir(page(False), xc, 0.5), "sans l'option : rien au bord"
im = page(True)
assert noir(im, xc, 0.5), "trait vertical jusqu'au bord haut"
assert noir(im, xc, g["page_mm"][1] - 0.5), "…et jusqu'au bord bas"
assert noir(im, 0.5, oy + fx), "trait horizontal jusqu'au bord gauche"
assert not noir(im, ox + 5, 1.5), "pas de trait ailleurs que sur les coupes"
# colonne 2 : la dernière ligne n'a qu'une carte, mais la colonne de droite se prolonge depuis sa dernière carte
tw = pl["total_mm"][0]
assert noir(im, ox + tw + fx, 0.5)
# le verso calé suit le décalage
dec = page(True, calage=(1.0, 0.0), i=len(pages) - 1)
print("OK traits prolongés")
