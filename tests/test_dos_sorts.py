"""Dos de sorts (pack Warhammer Quest) : un style « Dos de sort » à cinq familles, « SORT » en haut puis retourné en bas, roue au centre."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine.pack import Pack
from yacm_engine import styles as sty
from yacm_engine.graph import render_card

pk = Pack(ROOT / "PACKS" / "warhammer_quest")
assert not pk.errors, pk.errors
COUL = {"attaque": (231, 57, 37), "defense": (91, 179, 249), "soins": (154, 186, 106), "special": (255, 255, 255)}
for fam, (r, g, b) in COUL.items():
    assert pk.styles["dos_sort"]["type"] == "dos_sort" and pk.styles["dos_sort"]["groupe"] == "Dos de carte"
    assert not [i for i in pk.styles if i.startswith("dos_sort_")], "les anciens styles sont retirés"
    c = sty.new_card(pk, "dos_sort")
    c["valeurs"]["famille.choix"] = fam
    img = render_card(c, pk)
    assert (img.width(), img.height()) == (780, 1230)

    def encre(y0, y1, x0=60, x1=708):
        """Nombre de pixels de la couleur de la famille dans une bande horizontale."""
        n = 0
        for y in range(y0, y1, 3):
            for x in range(x0, x1, 3):
                p = img.pixelColor(x, y)
                n += abs(p.red() - r) < 30 and abs(p.green() - g) < 30 and abs(p.blue() - b) < 30
        return n
    assert encre(91, 262) > 800 and encre(874, 1045) > 800, fam                       # « SORT » en haut et en bas, dans la couleur de la famille
    centre = img.pixelColor(384, 576)
    assert centre.red() + centre.green() + centre.blue() > 150, "roue au centre"
    assert img.pixelColor(10, 10).red() < 10 and img.pixelColor(758, 1140).red() < 10, "fond noir"
# la roue est un objet libre fourni par le style : verrouillé au départ, déplaçable une fois déverrouillé, image remplaçable
c = sty.new_card(pk, "dos_sort")
assert len(c["objets"]) == 1 and c["objets"][0]["verrou"] is True and c["objets"][0]["fichier"] == "ILLUSTRATIONS/roue_sorts.png" and c["objets"][0]["id"]
assert sty.new_card(pk, "dos_sort")["objets"] is not c["objets"], "chaque carte a sa copie"
base = render_card(c, pk)
def encre_roue(img): return sum(1 for y in range(330, 830, 10) for x in range(130, 640, 10) if img.pixelColor(x, y).red() + img.pixelColor(x, y).green() > 200)
assert encre_roue(base) > 300
c["objets"][0].update({"verrou": False, "x": 384, "y": 300, "echelle": 0.5, "rot": 30})
bouge = render_card(c, pk)
assert bytes(bouge.constBits()) != bytes(base.constBits()) and encre_roue(bouge) < encre_roue(base) / 2, "roue déplacée, réduite et tournée"
c["objets"][0].update({"fichier": "ILLUSTRATIONS/amulette_crane.png", "x": 384, "y": 576, "echelle": 1.0, "rot": 0})
assert bytes(render_card(c, pk).constBits()) != bytes(base.constBits()), "image remplacée"
# changer de famille ne touche pas à l'illustration choisie
c["valeurs"]["famille.choix"] = "attaque"
assert c["objets"][0]["fichier"] == "ILLUSTRATIONS/amulette_crane.png"
# le texte du bas est retourné : même carte avec rotation 0 donne une image différente
c = sty.new_card(pk, "dos_sort")
a = bytes(render_card(c, pk).constBits())
c["valeurs"]["sous_titre.rotation"] = 0
assert bytes(render_card(c, pk).constBits()) != a
# dans l'interface : la roue est dans la liste des calques, verrouillée, puis déplaçable une fois déverrouillée
import tempfile
from yacm_app.workspace import Workspace
from yacm_app import ui
ws = Workspace(user=Path(tempfile.mkdtemp())); ws.create_project("p"); ws.open_project("p")
w = ui.MainWindow(ws); w.show(); w.action_new("dos_sort")
w.select("obj:o1"); assert w.is_locked("obj:o1") and not w.sp_x.isEnabled()
w.chk_lock.setChecked(False); assert w.sp_x.isEnabled() and w.sp_rot.isEnabled() and not w.b_change_img.isHidden()
x0 = w.card["objets"][0]["x"]; w.sp_x.setValue(round(x0) - 100); assert w.card["objets"][0]["x"] != x0
print("OK")
