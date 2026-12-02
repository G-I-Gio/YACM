"""Format « plie » : feuille imprimée sur une seule face, à plier puis coller (paires verso + recto, verso tourné de 180° pour le pli horizontal)."""
import os, subprocess, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QImage, QPainter
app = QApplication([])
from yacm_engine import mise_en_page as mp, impression as imp

pc = imp.plan((768, 1152), (63, 88), 1.5, 50)
tw, th = pc["total_mm"]                                         # 66 × 91 mm fond perdu compris
px = pc["dpi"] / 25.4

def image(cle):
    """Carte unie (rouge recto 'r*', bleue verso 'v*') avec un carré blanc dans l'angle haut-gauche : sert de repère d'orientation."""
    im = QImage(*pc["total"], QImage.Format_RGB32)
    im.fill(QColor("#c02020" if cle.startswith("r") else "#2040c0"))
    p = QPainter(im); p.fillRect(0, 0, 20, 20, QColor("#ffffff")); p.end()
    return im

def pixel(img, x_mm, y_mm):
    c = img.pixelColor(round(x_mm * px), round(y_mm * px)); return c.red(), c.green(), c.blue()

# grille de paires : A4 paysage, 4 colonnes × 1 paire ; A4 portrait, 3 colonnes
g, pages = mp.mise_en_forme([("r1", "v1")] * 5, pc, "plie", (210, 297), 5, "auto", "vertical")
assert (g["orientation"], g["colonnes"], g["lignes"], g["nombre"], g["pli"]) == ("paysage", 4, 1, 4, "horizontal"), g
assert [pg["cote"] for pg in pages] == ["plie", "plie"] and len(pages[0]["cases"]) == 8 and len(pages[1]["cases"]) == 2
assert pages[0]["cases"][:2] == [("r1", 0, "recto"), ("v1", 0, "verso")]
assert mp.mise_en_forme([("r", "v")], pc, "plie", (210, 297), 5, "portrait", "vertical")[0]["colonnes"] == 3
# carte sans dos : seulement la moitié recto
_, p0 = mp.mise_en_forme([("r1", None)], pc, "plie", (210, 297), 5, "auto", "vertical")
assert p0[0]["cases"] == [("r1", 0, "recto")]
# ne tient pas
try:
    mp.mise_en_forme([("r", "v")], pc, "plie", (100, 100), 5, "auto", "vertical"); raise AssertionError("aurait dû échouer")
except ValueError:
    pass

# pli horizontal : verso au-dessus (tourné de 180° : carré blanc en bas à droite), recto dessous (carré en haut à gauche)
g, pages = mp.mise_en_forme([("r1", "v1")], pc, "plie", (210, 297), 5, "auto", "vertical")
img = mp.apercu_page(pages[0], g, pc, image, False)
ox, oy = g["origine_mm"]
assert pixel(img, ox + 1, oy + 1) == (0x20, 0x40, 0xc0) and pixel(img, ox + tw - 1, oy + th - 1) == (255, 255, 255), "verso tourné de 180°"
assert pixel(img, ox + 1, oy + th + 1) == (255, 255, 255) and pixel(img, ox + 20, oy + th + 40) == (0xc0, 0x20, 0x20), "recto à l'endroit, sous le verso"
# traits de pli dans la marge, à la hauteur du pli, de chaque côté
yp = oy + th
assert pixel(img, ox - 2, yp) == (0, 0, 0) and pixel(img, ox + tw + 2, yp) == (0, 0, 0), "traits de pli (une seule paire : à droite de la dernière carte)"
assert pixel(img, ox - 2, yp + 5) == (255, 255, 255)
# écart au pli : le recto descend d'autant
g2, pages2 = mp.mise_en_forme([("r1", "v1")], pc, "plie", (210, 297), 5, "auto", "vertical", "horizontal", 2.0)
img2 = mp.apercu_page(pages2[0], g2, pc, image, False)
oy2 = g2["origine_mm"][1]
assert abs(oy2 - (oy - 1.0)) < 0.01, (oy, oy2)

# pli vertical : verso à gauche (non tourné), recto à droite
gv, pv = mp.mise_en_forme([("r1", "v1")], pc, "plie", (210, 297), 5, "portrait", "vertical", "vertical")
assert (gv["colonnes"], gv["lignes"]) == (1, 3), gv
iv = mp.apercu_page(pv[0], gv, pc, image, False)
ox, oy = gv["origine_mm"]
assert pixel(iv, ox + 1, oy + 1) == (255, 255, 255) and pixel(iv, ox + 30, oy + 40) == (0x20, 0x40, 0xc0), "verso à gauche, à l'endroit"
assert pixel(iv, ox + tw + 1, oy + 1) == (255, 255, 255) and pixel(iv, ox + tw + 30, oy + 40) == (0xc0, 0x20, 0x20), "recto à droite"
assert pixel(iv, ox + tw, oy - 2) == (0, 0, 0) and pixel(iv, ox + tw, oy + th + 2) == (0, 0, 0), "traits de pli en haut et sous la dernière ligne de paires"

# repères de coupe : posés sur les deux faces si demandés
cr = mp.apercu_page(pages[0], g, pc, image, True)
assert cr != img

# PDF
tmp = Path(tempfile.mkdtemp())
r = mp.ecrire_pdf(tmp / "plie.pdf", [("r1", "v1")] * 5, image, imp.plan((768, 1152), (63, 88), 1.5, 150), "plie", (210, 297), 5)
assert r["pages"] == 2 and r["par_feuille"] == 4 and r["orientation"] == "paysage", r
sortie = subprocess.run(["pdfinfo", str(tmp / "plie.pdf")], capture_output=True, text=True).stdout
assert "Pages:           2" in sortie, sortie
print("ok test_pli")
