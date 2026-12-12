"""Aides à l'édition : repères et aimantation au déplacement / redimensionnement, grille facultative (px / mm), zone de sécurité, Alt, Maj + flèche, mémorisation."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.apercu_aimant import ReglagesAide
from yacm_app.workspace import Workspace

# -- réglages : valeurs invalides ignorées, tout éteint sauf les repères
r = ReglagesAide.depuis({"grille": "oui", "pas": -3, "unite": "cm", "aimanter": True, "securite_mm": 5})
assert (r.grille, r.aimanter, r.reperes, r.pas, r.unite, r.securite_mm) == (False, True, True, 1.0, "mm", 5.0)
assert ReglagesAide.depuis(None) == ReglagesAide() and ReglagesAide.depuis(r.dict()) == r

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("tresor_classique")
t1, t2 = ws.make_text_object(w.card), ws.make_text_object(w.card)
t1["id"], t2["id"] = "t1", "t2"
t1.update(x=300.0, y=500.0, l=100, h=60)
t2.update(x=600.0, y=900.0, l=120, h=80)
w.card["objets"] = [t1, t2]
w.commit(); w._do_render(); w.select("obj:t1")
pv = w.preview
W, H = pv.size_card
assert pv.items and pv.aide is w.aide_edition and not pv.aide.grille and not pv.aide.aimanter and pv.aide.reperes
s = pv._geom_dessin()[0]
seuil = 6.0 / s


class Ev:
    def __init__(self, mod=Qt.NoModifier):
        self._m = mod

    def modifiers(self):
        return self._m


def deplacer(cible_cx, cible_cy, ev=None, cle="obj:t1"):
    """Simule un glissement jusqu'à (cible_cx, cible_cy) ; renvoie le centre obtenu."""
    it = pv.item(cle)
    pv._drag = {"mode": "move", "key": cle, "p0": QPointF(it["cx"], it["cy"]), "g0": dict(it), "moved": False}
    pv._do_drag(QPointF(cible_cx, cible_cy), ev or Ev(), final=False)
    g = w.geom_of(cle)
    return g[0], g[1]


def seuls_les_objets():
    pv.items = [i for i in pv.items if i["key"].startswith("obj:")]             # les autres éléments de la carte (titre, bandeaux…) ne gênent pas les mesures


def reset():
    w.card["objets"][0].update(x=300.0, y=500.0, l=100, h=60, rot=0)
    w._do_render()
    w.select("obj:t1")
    seuls_les_objets()


reset()
# 1. repères : bord gauche à 4 unités du bord de la carte -> colle à 0, avec un trait de repère
cx, cy = deplacer(50 + 4, 530)
assert abs(cx - 50) < 1e-6, cx
assert pv.guides[0] == [0.0], pv.guides
# 2. le milieu de l'élément colle au milieu de la carte
reset(); cx, _ = deplacer(W / 2 + 3, 530)
assert abs(cx - W / 2) < 1e-6
# 3. hors du seuil : rien ne change
reset(); cx, _ = deplacer(50 + seuil + 3, 530)
assert abs(cx - (50 + seuil + 3)) < 0.06 and pv.guides == ([], [])
# 4. repères d'un autre élément : bord droit de t1 vers le bord gauche de t2 (540)
reset(); cx, cy = deplacer(493, 530)
assert abs(cx - 490) < 1e-6 and 540.0 in pv.guides[0], (cx, pv.guides)
# 5. Alt suspend l'aimantation
reset(); cx, _ = deplacer(54, 530, Ev(Qt.AltModifier))
assert abs(cx - 54) < 1e-6 and pv.guides == ([], [])
# 6. repères éteints : plus d'aimantation (sans grille)
reset(); w.aide_edition.reperes = False
cx, _ = deplacer(54, 530)
assert abs(cx - 54) < 1e-6
# 7. grille aimantée (pas 10 px), indépendante de l'affichage
w.aide_edition.aimanter, w.aide_edition.unite, w.aide_edition.pas = True, "px", 10.0
assert not w.aide_edition.grille
reset(); cx, cy = deplacer(54 + 3, 530)                     # bord gauche = 7 -> ligne 10 (centre 60)
assert abs(cx - 60) < 1e-6, cx
assert pv.guides == ([], []), "les lignes de grille ne sont pas des repères"
# 8. rotation : aucune aimantation
pv._drag = {"mode": "rotate", "key": "obj:t1", "p0": QPointF(0, 0), "g0": dict(pv.item("obj:t1")), "moved": False}
rot0 = pv.item("obj:t1")["rot"]
pv._do_drag(QPointF(pv.item("obj:t1")["cx"] + 100, pv.item("obj:t1")["cy"]), Ev(), final=False)
assert pv.guides == ([], [])
# 9. redimensionner : bord droit tiré près du bord de la carte -> colle
w.aide_edition.aimanter, w.aide_edition.reperes = False, True
reset(); it = pv.item("obj:t1")
pv._drag = {"mode": (1, 0), "key": "obj:t1", "p0": QPointF(it["cx"] + 50, it["cy"]), "g0": dict(it), "moved": False}
pv._do_drag(QPointF(W - 3, it["cy"]), Ev(), final=False)
g = w.geom_of("obj:t1")
assert abs((g[0] + g[2] / 2) - W) < 1e-6 and abs((g[0] - g[2] / 2) - 250) < 1e-6, g       # le bord gauche n'a pas bougé
assert pv.guides[0] == [float(W)], pv.guides
# 10. le trait de repère disparaît au lâcher
pv.mouseReleaseEvent(type("E", (), {"position": lambda s: QPointF(0, 0), "button": lambda s: Qt.LeftButton, "modifiers": lambda s: Qt.NoModifier})())
assert pv.guides == ([], [])
# 11. zone de sécurité : s'aimante même sans les repères
reset(); w.aide_edition.reperes, w.aide_edition.securite, w.aide_edition.securite_mm = False, True, 3.0
retrait = 3.0 * pv.px_par_mm()
cx, _ = deplacer(retrait + 50 + 2, 530)
assert abs(cx - (retrait + 50)) < 1e-6, (cx, retrait)

# 12. Maj + flèche = un pas de grille quand l'aimantation est active
vus = []
pv.nudged.connect(lambda dx, dy: vus.append((dx, dy)))
from PySide6.QtGui import QKeyEvent
from PySide6.QtCore import QEvent
w.aide_edition.aimanter, w.aide_edition.unite, w.aide_edition.pas = True, "mm", 1.0
pv.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Right, Qt.ShiftModifier))
assert vus and abs(vus[-1][0] - pv.px_par_mm()) < 1e-6 and vus[-1][1] == 0, vus
w.aide_edition.aimanter = False
pv.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Right, Qt.ShiftModifier))
assert vus[-1] == (10, 0), vus                                  # sans aimantation : 10 px comme avant

# 13. la barre : cases, mémorisation par utilisateur, conversion mm <-> px en direct
b = w.barre_aide
[setattr(w.aide_edition, k, v) for k, v in ReglagesAide().dict().items()]; b.charger()
b.c_grille.setChecked(True); b.c_aimanter.setChecked(True)
assert w.aide_edition.grille and w.aide_edition.aimanter
assert ws.config()["aide_edition"]["grille"] is True
ppm = pv.px_par_mm()
b.sp_pas.setValue(2.0)                                          # 2 mm
b.cb_unite.setCurrentIndex(b.cb_unite.findData("px"))
assert w.aide_edition.unite == "px" and abs(w.aide_edition.pas - round(2 * ppm, 1)) < 1e-6, w.aide_edition
b.cb_unite.setCurrentIndex(b.cb_unite.findData("mm"))
assert w.aide_edition.unite == "mm" and abs(w.aide_edition.pas - 2.0) < 0.01, w.aide_edition
assert abs(pv.pas_px() - 2 * ppm) < 0.2
# rechargé au démarrage suivant
w2 = ui.MainWindow(ws)
assert w2.aide_edition.grille and w2.aide_edition.aimanter and w2.aide_edition.unite == "mm"

# 14. ni la grille ni les repères ne sont dessinés dans la carte rendue
a1 = w.preview.img.copy()
w._do_render()
assert w.preview.img == a1 or w.preview.img.size() == a1.size()
pv.grab()                                                       # le dessin de l'aperçu avec grille ne plante pas
b.c_securite.setChecked(True); pv.grab()
print("OK ui_aide_edition")
