"""Rotation des champs (texte ajusté, pastille, restriction) : angle enregistré dans la carte (`instance.rotation`), dessin tourné autour du centre,
élément d'aperçu tournable, rien dans le fichier à 0°."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine import Pack, render_card
from yacm_engine.check import check_pack
from yacm_engine.styles import managed_map, new_card
from yacm_engine.uimodel import calques

def octets(img):
    return bytes(img.constBits())

tmp = Path(tempfile.mkdtemp())
pk = Pack(ROOT / "exemples" / "cartes_classiques")
assert not pk.errors and not check_pack(pk)
assert calques(pk, "carte_jeu")["rang"]["rotation"] == "rang.rotation"
assert managed_map(pk, "carte_jeu")["rang.rotation"] == "placement"           # un style fixe l'angle avec la position

def carte(rot=None):
    c = new_card(pk, "classique"); c["valeurs"]["rang.texte"] = "Q"; c["valeurs"]["couleur.choix"] = "pique"
    c["valeurs"]["rang.peinture"] = {"type": "couleur", "couleur": "#00ff00"}
    c["valeurs"]["rang_bas.peinture"] = {"type": "couleur", "couleur": "#00ff00"}
    if rot is not None:
        c["valeurs"]["rang.rotation"] = rot
    return c

# 1. 0° ou absent : même image ; un angle change l'image et reste centré sur la zone
a, b = render_card(carte(), pk), render_card(carte(0), pk); assert octets(a) == octets(b)
img, rep = render_card(carte(30), pk, with_report=True)
assert octets(img) != octets(a)
it = next(i for i in rep.items if i["key"] == "rang")
assert it["rot"] == 30 and it["rotatable"] and it["cx"] == 75 and it["cy"] == 75, it

# 2. l'encre tournée tient dans le rectangle tourné de la zone [20, 20, 110, 110] (centre 75, 75)
import math
def hors_zone(img, cx, cy, w, h, ang, x0=0, y0=0, x1=200, y1=200, marge=3):
    n = 0; t = math.radians(-ang)
    for y in range(y0, y1):
        for x in range(x0, x1):
            p = img.pixelColor(x, y)
            if p.green() > 150 and p.red() < 100 and p.blue() < 100:
                dx, dy = x - cx, y - cy
                lx, ly = dx * math.cos(t) - dy * math.sin(t), dx * math.sin(t) + dy * math.cos(t)
                n += abs(lx) > w / 2 + marge or abs(ly) > h / 2 + marge
    return n
assert hors_zone(img, 75, 75, 110, 110, 30) == 0
img2 = render_card(carte(-70), pk)
assert hors_zone(img2, 75, 75, 110, 110, -70) == 0 and octets(img2) != octets(img)

# 3. interface : champ déverrouillé → rotation par la poignée, le champ numérique et les boutons ±90°
from yacm_app import ui
from yacm_app.workspace import Workspace
root = tmp / "app"; shutil.copytree(ROOT / "DATA", root / "DATA"); shutil.copytree(ROOT / "exemples" / "cartes_classiques", root / "PACKS" / "cartes_classiques")
ws = Workspace(root=root, user=tmp / "u")
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show(); w.action_new("classique")
w.select("rang")
w.chk_lock.setChecked(False)
assert w.sp_rot.isEnabled() and w.b_rm90.isEnabled()
g = w.geom_of("rang"); assert g[4] == 0
w._geometry_from_preview("rang", {"cx": g[0], "cy": g[1], "w": g[2], "h": g[3], "rot": 30.0}, True)
assert w.card["valeurs"]["rang.rotation"] == 30.0 and w.geom_of("rang")[4] == 30.0 and w.sp_rot.value() == 30
w.sp_rot.setValue(45); assert w.card["valeurs"]["rang.rotation"] == 45
w._rot_by(90); assert w.card["valeurs"]["rang.rotation"] == 135
w._rot_by(90); assert w.card["valeurs"]["rang.rotation"] == -135                      # ramené entre −180° et 180°
w.sp_rot.setValue(0); assert "rang.rotation" not in w.card["valeurs"], "0° : rien dans le fichier"
w.sp_rot.setValue(20); w.reset_position(); assert "rang.rotation" not in w.card["valeurs"]    # « remettre à la position du style » remet aussi l'angle
w.chk_lock.setChecked(True); assert not w.sp_rot.isEnabled() and not w.b_rp90.isEnabled()
w._rot_by(90); assert "rang.rotation" not in w.card["valeurs"], "verrouillé : aucune rotation"
w.select("rang_bas"); w.chk_lock.setChecked(False); assert w._rotatable("rang_bas") and w.sp_rot.isEnabled()   # chaque champ a sa propre rotation

# 4. nœuds du pack WHQ : restriction de classe et pastille d'or
ws2 = Workspace(user=tmp / "u2"); ws2.create_project("x"); ws2.open_project("x")
c = ws2.new_card("tresor_classique")
c["etats"] = {**(c.get("etats") or {}), "pastille": "oui", "restriction": "oui"}
base, rb = render_card(c, ws2.pack, with_report=True)
for cle in ("restriction", "pastille"):
    c["valeurs"][f"{cle}.rotation"] = 12
    r, rep = render_card(c, ws2.pack, with_report=True)
    assert octets(r) != octets(base), cle
    it = next(i for i in rep.items if i["key"] == cle); assert it["rot"] == 12 and it["rotatable"], it
    c["valeurs"].pop(f"{cle}.rotation")
assert octets(render_card(c, ws2.pack)) == octets(base)
print("rotation des champs OK")
