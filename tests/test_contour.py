"""Contour de texte : modes (couleur unie, dégradé du texte étendu, dégradé), épaisseur, désactivé par défaut."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import render_card

ws = Workspace(user=Path(tempfile.mkdtemp()))
c = ws.new_card("dos_simple_catacombes")
def px(contour, x=300, y=130):
    c["valeurs"]["titre.contour"] = contour
    c["valeurs"]["image_fond.actif"] = False
    return render_card(c, ws.pack)
def dark_around(img):
    """nombre de pixels noirs hors du texte jaune, dans la bande du titre"""
    n = 0
    for y in range(14, 170, 2):
        for x in range(20, 748, 2):
            col = img.pixelColor(x, y)
            n += col.red() < 30 and col.green() < 30
    return n
none = render_card({**c, "valeurs": {**c["valeurs"], "titre.contour": None, "image_fond.actif": False}}, ws.pack)
noir = px({"ep": 10, "peinture": {"type": "couleur", "couleur": "#000000"}})
rouge = px({"ep": 10, "peinture": {"type": "couleur", "couleur": "#ff0000"}})
fin = px({"ep": 2, "peinture": {"type": "couleur", "couleur": "#ff0000"}})
txt = px({"ep": 10, "peinture": {"type": "texte"}})
def count(img, test):
    return sum(1 for y in range(14, 175) for x in range(20, 748) if test(img.pixelColor(x, y)))
red = lambda q: q.red() > 200 and q.green() < 60
yellow = lambda q: q.red() > 200 and q.green() > 200 and q.blue() < 60
assert count(none, red) == 0 and count(rouge, red) > count(fin, red) > 0, "épaisseur : plus de pixels de contour"
assert count(txt, yellow) > count(none, yellow) * 1.1, "contour « dégradé du texte » : la couleur du texte s'étend autour"
assert count(noir, yellow) == count(none, yellow), "le contour est dessous : le texte ne change pas"
print("OK")
