"""Redimensionner un élément à la souris (poignées) : la taille suit exactement le pointeur, même pour un élément dont la zone affichée peut dépasser la zone enregistrée
(texte riche) et quand l'aperçu n'est pas redessiné entre deux mouvements. Régression : la hauteur rétrécissait de plus en plus vite que la souris."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QEvent, QPointF, QPoint, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
from yacm_engine.styles import type_of_style

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
nid = ws.dupliquer_type("equipement", "Essai poignées")
iid = ws.ajouter_element(nid, "texte_riche", {"nom": "Riche"})
sid = next(i for i, s in ws.pack.styles.items() if type_of_style(ws.pack, s) == nid)
w = ui.MainWindow(ws)
w.resize(1500, 950)
w.show()
w.dirty = False
w.action_new(sid)
app.processEvents()
pv = w.preview
pv.aide.reperes = False                                                         # pas d'aimantation : on mesure la poignée seule


def envoyer(t, pos, btn, btns):
    app.sendEvent(pv, QMouseEvent(t, QPointF(pos), QPointF(pv.mapToGlobal(pos)), btn, btns, Qt.NoModifier))


def glisser(cle, poignee, dx, dy, etapes=5):
    """Tire la poignée (hx, hy) de `dx, dy` pixels de carte, en `etapes` mouvements sans redessiner la carte entre deux."""
    s, ox, oy = pv._geom_dessin()
    cx, cy, ww, hh, _ = w.geom_of(cle)
    x, y = cx + poignee[0] * ww / 2, cy + poignee[1] * hh / 2
    pt = lambda a, b: QPoint(int(round(ox + a * s)), int(round(oy + b * s)))
    envoyer(QEvent.MouseButtonPress, pt(x, y), Qt.LeftButton, Qt.LeftButton)
    for k in range(1, etapes + 1):
        envoyer(QEvent.MouseMove, pt(x + dx * k / etapes, y + dy * k / etapes), Qt.NoButton, Qt.LeftButton)
    envoyer(QEvent.MouseButtonRelease, pt(x + dx, y + dy), Qt.LeftButton, Qt.NoButton)
    QTest.qWait(400)                                                            # la carte est redessinée (comme entre deux gestes réels)


def deverrouiller():
    w.card["verrous"] = {k: False for k in w.card["verrous"]}
    pv.locks = {k: False for k in pv.locks}


w.select(iid)
deverrouiller()
cx, cy, ww, hh, _ = w.geom_of(iid)
haut, gauche = cy - hh / 2, cx - ww / 2

glisser(iid, (1, 1), -100, -75)                                                 # coin bas-droite vers le haut-gauche
cx, cy, ww, hh, _ = w.geom_of(iid)
assert abs(ww - 588) <= 2 and abs(hh - 325) <= 2, (ww, hh)
assert abs((cy - hh / 2) - haut) <= 1.5 and abs((cx - ww / 2) - gauche) <= 1.5          # le coin opposé ne bouge pas

deverrouiller()
glisser(iid, (-1, -1), 50, 50)                                                  # coin haut-gauche vers le bas-droite
cx, cy, ww, hh, _ = w.geom_of(iid)
assert abs(ww - 538) <= 2 and abs(hh - 275) <= 2, (ww, hh)
assert abs((cy + hh / 2) - (haut + 325)) <= 1.5 and abs((cx + ww / 2) - (gauche + 588)) <= 1.5

deverrouiller()
glisser(iid, (0, 1), 0, 120, etapes=8)                                          # poignée du bas, vers le bas : la hauteur grandit d'autant
cx, cy, ww, hh, _ = w.geom_of(iid)
assert abs(hh - 395) <= 2 and abs(ww - 538) <= 2, (ww, hh)

# un seul pas d'historique pour tout le geste
w.action_undo()
assert abs(w.geom_of(iid)[3] - 275) <= 2
print("OK ui_redimension_poignees")
