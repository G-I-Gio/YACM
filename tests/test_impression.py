"""Impression, lot 1 : tailles physiques et fond perdu calculé depuis les bords de la carte (moteur, sans interface)."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QImage, QPainter
app = QApplication([])
from yacm_engine import impression as imp
from yacm_engine.pack import Pack
from yacm_engine import styles as sty

pk = Pack(ROOT / "PACKS" / "warhammer_quest")
assert not pk.errors, pk.errors

# 1. réglages du pack, et défauts neutres sans déclaration
prm = imp.parametres(pk)
assert prm == {"taille_mm": [60.0, 90.0], "fond_perdu_mm": 2.0, "dpi": 600, "bord_blanc_mm": 4.0, "coins": "simple", "rayon_coin_mm": 3.5, "visuel_rayon_mm": 2.5, "reperes_mode": "tirets", "reperes_faces": "verso"}, prm
pk.manifest["export"]["impression"] = {"taille_mm": [60, 90], "fond_perdu_mm": 5, "dpi": 300, "bord_blanc_mm": 4, "coins": "arrondi", "rayon_coin_mm": 3.5}          # la suite du test suppose ces réglages (indépendants des défauts du pack)
class Vide: manifest = {}; format = (800, 600)
v = imp.parametres(Vide())
assert v["fond_perdu_mm"] == imp.FOND_PERDU_MM_DEFAUT and v["dpi"] == 300 and v["taille_mm"] == [67.7, 50.8] and v["bord_blanc_mm"] == 0 and v["coins"] == "simple", v
class Faux: manifest = {"export": {"impression": {"taille_mm": [0, "x"], "fond_perdu_mm": -2, "dpi": "?"}}}; format = (800, 600)
assert imp.parametres(Faux())["dpi"] == 300 and imp.parametres(Faux())["fond_perdu_mm"] == imp.FOND_PERDU_MM_DEFAUT, "valeurs invalides ignorées"

# 2. plan physique : 60×90 mm + 5 mm de fond perdu = 70×100 mm ; 768×1152 est exactement 2:3 (aucune déformation)
p = imp.plan((768, 1152), (60, 90), 5, 300)
assert p["coupe"] == (709, 1063) and p["fond"] == (59, 59) and p["total"] == (827, 1181) and p["total_mm"] == (70, 100)
assert abs(p["deformation"]) < 0.1
n = imp.plan((768, 1152), (60, 90), 5, 325.12)
assert abs(n["ppm"][0] - 12.8) < 0.01 and n["coupe"] == (768, 1152), "résolution d'origine : 12,8 px/mm"
assert abs(imp.plan((768, 1152), (58, 90), 5, 300)["deformation"] + 3.3) < 0.3, "un autre rapport est signalé en %"
assert imp.plan((768, 1152), (60, 90), 0, 300)["total"] == (709, 1063)

# 3. fond perdu : modes sur une image synthétique (haut noir, bas brun, côtés crème, médaillon vert au bord haut)
def cible():
    im = QImage(200, 300, QImage.Format_RGB32); im.fill(QColor("#f0e0b0"))
    q = QPainter(im); q.fillRect(0, 0, 200, 20, QColor("#000000")); q.fillRect(0, 280, 200, 20, QColor("#3f3124")); q.fillRect(150, 0, 40, 20, QColor("#00aa00")); q.end()
    return im
def pix(im, x, y):
    c = im.pixelColor(x, y); return (c.red(), c.green(), c.blue())
c = cible()
un = imp.fond_perdu(c, 20, 20)
assert (un.width(), un.height()) == (240, 340)
assert imp.couleur_fond_perdu(c) == (0x1f, 0x18, 0x12), imp.couleur_fond_perdu(c)
moy = pix(un, 3, 3)
assert pix(un, 120, 5) == moy and pix(un, 5, 170) == moy and pix(un, 235, 335) == moy and pix(un, 170, 5) == moy, "une seule couleur unie"
assert pix(un, 120, 170) == pix(c, 100, 150), "la carte est intacte"
cl = imp.fond_perdu(c, 20, 20, "couleur", "#ff0000")
assert pix(cl, 3, 3) == (255, 0, 0) and pix(cl, 120, 335) == (255, 0, 0) and pix(cl, 120, 170) == pix(c, 100, 150)
assert imp.fond_perdu(c, 0, 0).size() == c.size()
tr = QImage(40, 40, QImage.Format_ARGB32); tr.fill(Qt_transparent := QColor(0, 0, 0, 0))
assert pix(imp.fond_perdu(tr, 4, 4), 1, 1) == (255, 255, 255), "transparent = papier blanc"

# 4. dos fourni en PNG : amené à la taille de la carte sans déformation
dos = QImage(768, 1146, QImage.Format_RGB32); dos.fill(QColor("#102030"))
a = imp.adapter_a_la_carte(dos, (768, 1152))
assert (a.width(), a.height()) == (768, 1152) and pix(a, 384, 576) == (0x10, 0x20, 0x30)
assert imp.adapter_a_la_carte(a, (768, 1152)) is a
petit = QImage(384, 576, QImage.Format_RGB32); petit.fill(QColor("#ffffff"))
assert imp.adapter_a_la_carte(petit, (768, 1152)).size().width() == 768
large = QImage(1000, 1152, QImage.Format_RGB32); large.fill(QColor("#ffffff"))
assert imp.adapter_a_la_carte(large, (768, 1152)).size().height() == 1152, "plus large : rogné au centre"

# 5. cartes réelles du pack : les fonds perdus annoncés (Événement Donjon noir, Événement Simple #3f3124)
def rendu(style, **kw):
    kw.setdefault("bord", {"mm": 0})                                  # ces contrôles portent sur le visuel plein cadre
    img, pl = imp.rendre_pour_impression(sty.new_card(pk, style), pk, **kw); return img, pl
img, pl = rendu("evenement_donjon")
assert (img.width(), img.height()) == (827, 1181) and pl["total_mm"] == (70, 100)
assert pix(img, 413, 20) == (0, 0, 0) and pix(img, 10, 600) == (0, 0, 0) and pix(img, 815, 1170) == (0, 0, 0)
img, _ = rendu("evenement_simple")
for x, y in ((413, 20), (10, 600), (815, 1170)):
    assert all(abs(a - b) < 6 for a, b in zip(pix(img, x, y), (0x3f, 0x31, 0x24))), (x, y, pix(img, x, y))
img2, pl2 = rendu("evenement_simple", taille_mm=(63, 88), fond_perdu_mm=3, dpi=150)
assert pl2["total_mm"] == (69, 94) and abs(pl2["deformation"]) > 3 and (img2.width(), img2.height()) == pl2["total"]
img3, _ = rendu("evenement_simple", mode="couleur", couleur="#123456")
assert pix(img3, 5, 5) == (0x12, 0x34, 0x56)
print("OK")


# 4. bord blanc : ajouté, jamais pris sur le visuel (proportions gardées, le bord s'ajuste)
b = imp.plan((768, 1152), (60, 90), 5, 300, 4.5)
vx, vy, vw, vh = b["visuel"]
assert b["deformation"] == 0 and abs(vw / vh - 768 / 1152) < 0.005, (vw, vh)
assert abs(vx / 11.811 - 4.5) < 0.1 and abs(vy / 11.811 - 6.75) < 0.15 and vx * 2 + vw == 709 and abs(vy * 2 + vh - 1063) <= 1, b["visuel"]     # 4,5 mm sur les côtés, 6,75 mm en haut et en bas
assert imp.plan((768, 1152), (60, 90), 5, 300)["visuel"] == (0, 0, 709, 1063), "sans bord : le visuel remplit la carte"
assert imp.plan((768, 1152), (60, 90), 5, 300, 40)["visuel"] == (0, 0, 709, 1063), "bord impossible : ignoré"
carte = sty.new_card(pk, "evenement_donjon")
for coins in ("simple", "arrondi"):
    im, pl = imp.rendre_pour_impression(carte, pk, bord={"mm": 4.0, "coins": coins, "rayon_mm": 3.5})
    assert (im.width(), im.height()) == pl["total"] == (827, 1181)
    fx, fy = pl["fond"]
    assert QColor(im.pixel(fx + 8, fy + 8)).name() == "#ffffff", "bord blanc dans l'angle"
    assert QColor(im.pixel(fx + pl["coupe"][0] // 2, fy + 8)).name() == "#ffffff", "bord blanc en haut"
    arc = [QColor(im.pixel(fx + i, fy + j)).name() for i in range(0, 44) for j in range(0, 44)]
    assert (len(set(arc)) > 1) == (coins == "arrondi"), (coins, len(set(arc)))                     # arc guide seulement en mode arrondi
sans, _ = imp.rendre_pour_impression(carte, pk, bord={"mm": 0})
assert (sans.width(), sans.height()) == (827, 1181) and QColor(sans.pixel(70, 70)).name() != "#ffffff", "bord 0 : plein cadre"
defaut, _ = imp.rendre_pour_impression(carte, pk)
assert defaut.pixel(300, 300) == imp.rendre_pour_impression(carte, pk, bord={"mm": 4.0, "coins": "arrondi", "rayon_mm": 3.5})[0].pixel(300, 300), "défaut = réglage du pack"
print("bord blanc OK")

# bord manuel (gauche, haut, droite, bas) et angles du visuel arrondis
from PySide6.QtGui import QColor, QImage
auto = imp.plan((768, 1152), (60, 90), 3.0, 300, 4.5)
assert abs(auto["bords_mm"][0] - 4.5) < 0.05 and auto["bords_mm"][1] > 6, "bord automatique : plus épais en haut et en bas (proportions gardées)"
man = imp.plan((768, 1152), (60, 90), 3.0, 300, [4.5, 4.5, 4.5, 4.5])
assert all(abs(b - 4.5) < 0.05 for b in man["bords_mm"]) and abs(man["deformation"]) > 3, man["deformation"]
man2 = imp.plan((768, 1152), (60, 90), 3.0, 300, [3, 5, 7, 1])
assert [round(b, 1) for b in man2["bords_mm"]] == [3.0, 5.0, 7.0, 1.0]
assert imp.plan((768, 1152), (60, 90), 3.0, 300, [40, 0, 40, 0])["visuel"][:2] == (0, 0), "bords trop grands : ignorés"
assert imp.plan((768, 1152), (60, 90), 3.0, 300, [0, 0, 0, 0])["visuel"][:2] == (0, 0)
assert imp.parametres(type("P", (), {"manifest": {"export": {"impression": {"bord_blanc_mm": [3, 4, 5, 6], "visuel_rayon_mm": 2}}}, "format": (768, 1152)})())["bord_blanc_mm"] == [3.0, 4.0, 5.0, 6.0]
im = QImage(768, 1152, QImage.Format_RGB32); im.fill(QColor("#000000"))
carre = imp.habiller(im, auto, "simple", 3.5, 0.0)
rond = imp.habiller(im, auto, "simple", 3.5, 3.0)
vx, vy, vw, vh = auto["visuel"]
assert carre.pixelColor(vx + 1, vy + 1).red() == 0, "angles droits : le visuel remplit son cadre"
assert rond.pixelColor(vx + 1, vy + 1).red() == 255 and rond.pixelColor(vx + vw // 2, vy + vh // 2).red() == 0, "angle arrondi : le blanc apparaît derrière le coin"
assert rond.pixelColor(vx + vw // 2, vy + 2).red() == 0, "le milieu du bord du visuel reste plein"
print("bord manuel + angles du visuel OK")

# résolutions élevées : bornées, une carte démesurée est refusée, le PDF s'écrit à 1200 dpi
assert imp.borner_dpi(800) == 800 and imp.borner_dpi(1200) == 1200 and imp.borner_dpi(10**6) == imp.DPI_MAX and imp.borner_dpi(-3) == 300
class Gros: manifest = {"export": {"impression": {"dpi": 10**6}}}; format = (800, 600)
assert imp.parametres(Gros())["dpi"] == imp.DPI_MAX
try:
    rendu("evenement_simple", taille_mm=(2000, 3000), fond_perdu_mm=3, dpi=2400); raise SystemExit("carte démesurée acceptée")
except ValueError as e:
    assert "trop grande" in str(e), e
print("OK résolutions moteur")
