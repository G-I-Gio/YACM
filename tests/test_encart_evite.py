"""Un encart de texte posé à la main peut éviter les images (et autres encarts) dont « Le texte contourne cet objet » est coché :
son texte se range dans les espaces libres, encart droit ou tourné ; sans la case, rien ne change."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QGuiApplication, QImage
app = QGuiApplication([])
from yacm_engine import render_card
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp()); root = tmp / "app"
shutil.copytree(ROOT / "DATA", root / "DATA"); shutil.copytree(ROOT / "exemples" / "cartes_classiques", root / "PACKS" / "cartes_classiques")
ws = Workspace(root=root, user=tmp / "u"); ws.create_project("J"); ws.open_project("j")
VERT = {"type": "couleur", "couleur": "#00ff00"}
TEXTE = "Un texte d'encart assez long qui doit passer autour du symbole central sans le recouvrir du tout"
ART = QImage(str(ws.pack.abspath("pique_grand.png"))).convertToFormat(QImage.Format_ARGB32)

def carte(evite, rot=0, **img):
    c = ws.new_card("classique")
    im = ws.make_image_object(c, "pique_grand.png"); im.update({"x": 375, "y": 300, "echelle": 1.0, "contour": True, "dessus": True}); im.update(img)
    t = ws.make_text_object(c); t.update({"id": "o2", "x": 375, "y": 300, "l": 600, "h": 400, "markup": TEXTE, "taille": None, "gras": False, "couleur": VERT,
                                          "rot": rot, "dessus": True})
    if evite:
        t["evite"] = True
    c["objets"] = [im, t]
    return c

def octets(img):
    return bytes(img.constBits())

def vert_dans_image(img, o):
    """Nombre de pixels verts (texte de l'encart) qui tombent sur les pixels opaques de l'image `o`."""
    n = 0
    s = o.get("echelle", 1.0)
    for y in range(ART.height()):
        for x in range(0, ART.width()):
            if ART.pixelColor(x, y).alpha() > 128:
                X, Y = int(o["x"] + (x - ART.width() / 2) * s), int(o["y"] + (y - ART.height() / 2) * s)
                if 0 <= X < img.width() and 0 <= Y < img.height():
                    p = img.pixelColor(X, Y)
                    n += p.green() > 150 and p.red() < 100 and p.blue() < 100
    return n

# 1. sans la case : le texte passe sur l'image ; avec la case : plus aucun pixel de texte sur l'image, encart droit ou tourné
for rot in (0, 20, -35):
    c0, c1 = carte(False, rot), carte(True, rot)
    i0, i1 = render_card(c0, ws.pack), render_card(c1, ws.pack)
    assert vert_dans_image(i0, c0["objets"][0]) > 50, rot
    assert vert_dans_image(i1, c1["objets"][0]) == 0, (rot, vert_dans_image(i1, c1["objets"][0]))
    assert octets(i0) != octets(i1)

# 2. case décochée = comportement d'avant (clé absente ou fausse : même image)
a = carte(False); b = carte(False); b["objets"][1]["evite"] = False
ia, ib = render_card(a, ws.pack), render_card(b, ws.pack); assert octets(ia) == octets(ib)

# 3. une image dont la case « contourne » est décochée n'est pas évitée
c = carte(True, contour=False); i = render_card(c, ws.pack)
c_ref = carte(False, contour=False); assert octets(i) == octets(render_card(c_ref, ws.pack))

# 4. un autre encart qui contourne est évité à son tour ; un encart qui ne contourne pas ne l'est pas
c = carte(True); c["objets"].pop(0)
autre = ws.make_text_object(c); autre.update({"id": "o3", "x": 375, "y": 300, "l": 160, "h": 160, "markup": "", "contour": True, "dessus": True, "cadre": {"actif": True, "couleur": "#000000", "epaisseur": 3, "fond": "#0000ff"}})
c["objets"].insert(0, autre)             # dessiné sous le texte de l'encart
img = render_card(c, ws.pack)
def vert_dans_rect(img, x0, y0, x1, y1):
    return sum(1 for y in range(y0, y1) for x in range(x0, x1) if img.pixelColor(x, y).green() > 150 and img.pixelColor(x, y).red() < 100 and img.pixelColor(x, y).blue() < 100)
assert vert_dans_rect(img, 295, 220, 455, 380) == 0
autre["contour"] = False
assert vert_dans_rect(render_card(c, ws.pack), 295, 220, 455, 380) > 50

# 5. mode choisi sur l'image : « texte à droite » = le texte reste à droite de l'image
c = carte(True, contour_mode="droite", x=200); img = render_card(c, ws.pack)
assert vert_dans_image(img, c["objets"][0]) == 0
gauche = sum(1 for y in range(190, 400) for x in range(75, 290) if img.pixelColor(x, y).green() > 150 and img.pixelColor(x, y).red() < 100)
assert gauche == 0, gauche                       # sur la hauteur de l'image, rien à gauche de son bord droit
droite = sum(1 for y in range(190, 400) for x in range(300, 675) if img.pixelColor(x, y).green() > 150 and img.pixelColor(x, y).red() < 100)
assert droite > 50, droite
print("encart évite OK")
