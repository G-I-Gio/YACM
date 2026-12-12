"""Sélection multiple (Maj + clic sur l'aperçu, Ctrl + clic dans la liste des calques) : alignement de plusieurs éléments, répartition à intervalles égaux, verrous, historique."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine import alignement as al
from yacm_app import ui
from yacm_app.workspace import Workspace

# -- géométrie pure
b = [(0, 0, 10, 10), (50, 0, 10, 10), (14, 0, 10, 10)]
assert al.repartir(b, "horizontal") == [(0, 0.0), (0.0, 0.0), (11.0, 0.0)], al.repartir(b, "horizontal")
assert al.repartir([(0, 0, 10, 10), (0, 14, 10, 10), (0, 50, 10, 10)], "vertical")[1] == (0.0, 11.0)
assert al.repartir(b[:2], "horizontal") == [(0.0, 0.0)] * 2 and al.repartir(b, "diagonale") == [(0.0, 0.0)] * 3
assert al.union([(0, 0, 10, 10), (50, 20, 10, 10)]) == (0, 0, 60, 30)

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("tresor_classique")
objs = []
for i, (x, y, l, h) in enumerate(((100, 300, 100, 60), (230, 400, 60, 100), (600, 500, 140, 80), (400, 800, 50, 50)), 1):
    o = ws.make_text_object(w.card)
    o["id"] = f"t{i}"
    o.update(x=float(x), y=float(y), l=l, h=h)
    objs.append(o)
w.card["objets"] = objs
w.commit()
w.refresh_layers()
w.render_now() if hasattr(w, "render_now") else w._do_render()
QTest.qWait(400)
box = lambda k: al.boite(*w.geom_of(k))

# sélection : principal + ajouts (Ctrl + clic dans la liste), un clic simple la remet à un seul élément
w.select("obj:t1")
assert w._cles_selection() == ["obj:t1"]
w.preview.basculer_multi("obj:t2")
w.preview.basculer_multi("obj:t3")
assert w._cles_selection() == ["obj:t1", "obj:t2", "obj:t3"] and w.preview.multi == ["obj:t2", "obj:t3"]
assert w.cb_align_ref.findData("@sel") >= 0 and w.cb_align_ref.findData("obj:t2") < 0 and w.cb_align_ref.findData("obj:t4") >= 0
assert all(b.isEnabled() for b in w.b_repartir.values())
w.preview.basculer_multi("obj:t3")                                  # retrait
assert w._cles_selection() == ["obj:t1", "obj:t2"] and not any(b.isEnabled() for b in w.b_repartir.values())      # deux éléments : pas de répartition
w.preview.basculer_multi("obj:t3")

# Ctrl + clic dans la liste des calques
w.select("obj:t4")
w.layers.setCurrentRow(next(i for i in range(w.layers.count()) if w.layers.item(i).data(Qt.UserRole) == "obj:t1"))   # clic simple : un seul élément
assert w.sel == "obj:t1" and w.preview.multi == []
QApplication.keyboardModifiers = staticmethod(lambda: Qt.ControlModifier)
w.layers.setCurrentRow(next(i for i in range(w.layers.count()) if w.layers.item(i).data(Qt.UserRole) == "obj:t2"))
assert w.sel == "obj:t1" and w.preview.multi == ["obj:t2"], (w.sel, w.preview.multi)
QApplication.keyboardModifiers = staticmethod(lambda: Qt.NoModifier)

# alignement de plusieurs éléments sur la sélection : tous les bords gauches au plus à gauche
w.select("obj:t1")
for k in ("obj:t2", "obj:t3"):
    w.preview.basculer_multi(k)
w.cb_align_ref.setCurrentIndex(w.cb_align_ref.findData("@sel"))
w._aligner("gauche")
gauches = [box(k)[0] for k in ("obj:t1", "obj:t2", "obj:t3")]
assert max(gauches) - min(gauches) < 0.1 and abs(gauches[0] - 50) < 0.1, gauches
w._aligner("bas")
bas = [box(k)[1] + box(k)[3] for k in ("obj:t1", "obj:t2", "obj:t3")]
assert max(bas) - min(bas) < 0.1, bas
assert abs(box("obj:t4")[0] + box("obj:t4")[2] / 2 - 400) < 0.1                            # l'élément hors sélection n'a pas bougé
# sur la carte : chacun va au bord de la carte
W, H = w.data.format_of(w.card.get("type"))
w.cb_align_ref.setCurrentIndex(0)
w._aligner("droite")
assert all(abs(box(k)[0] + box(k)[2] - W) < 0.1 for k in ("obj:t1", "obj:t2", "obj:t3"))
# sur un élément hors sélection
w.cb_align_ref.setCurrentIndex(w.cb_align_ref.findData("obj:t4"))
w._aligner("centre")
assert all(abs(box(k)[0] + box(k)[2] / 2 - 400) < 0.1 for k in ("obj:t1", "obj:t2", "obj:t3"))

# répartition horizontale : vides égaux, extrémités fixes
for o, x in zip(w.card["objets"][:3], (50.0, 120.0, 500.0)):
    o["x"] = x
w.commit()
av = [box(k) for k in ("obj:t1", "obj:t2", "obj:t3")]
w._repartir("horizontal")
ap = [box(k) for k in ("obj:t1", "obj:t2", "obj:t3")]
assert abs(ap[0][0] - av[0][0]) < 0.1 and abs(ap[2][0] - av[2][0]) < 0.1, (av, ap)
ordre = sorted(ap)
v1 = ordre[1][0] - (ordre[0][0] + ordre[0][2])
v2 = ordre[2][0] - (ordre[1][0] + ordre[1][2])
assert abs(v1 - v2) < 0.1, (v1, v2)
# répartition verticale
for o, y in zip(w.card["objets"][:3], (300.0, 330.0, 900.0)):
    o["y"] = y
w.commit()
w._repartir("vertical")
ap = sorted(box(k) for k in ("obj:t1", "obj:t2", "obj:t3"))
assert abs((ap[1][1] - (ap[0][1] + ap[0][3])) - (ap[2][1] - (ap[1][1] + ap[1][3]))) < 0.1

# un élément verrouillé empêche la répartition et ne bouge pas à l'alignement
o2 = next(o for o in w.card["objets"] if o["id"] == "t2")
o2["verrou"] = True
w.refresh_props()
assert w.is_locked("obj:t2")
if True:
    assert not any(b.isEnabled() for b in w.b_repartir.values())
    x2 = box("obj:t2")
    w.cb_align_ref.setCurrentIndex(0)
    w._aligner("gauche")
    assert box("obj:t2") == x2 and abs(box("obj:t1")[0]) < 0.1

# Maj + clic réel sur l'aperçu
w.select("obj:t1")
w.render_now() if hasattr(w, "render_now") else w._do_render()
QTest.qWait(400)
sc, ox, oy = w.preview._geom_dessin()
def clic(cle, mod):
    it = w.preview.item(cle)
    pos = QPointF(ox + it["cx"] * sc, oy + it["cy"] * sc)
    w.preview.mousePressEvent(QMouseEvent(QEvent.MouseButtonPress, pos, pos, Qt.LeftButton, Qt.LeftButton, mod))
    w.preview.mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease, pos, pos, Qt.LeftButton, Qt.NoButton, mod))
clic("obj:t4", Qt.ShiftModifier)
assert w.sel == "obj:t1" and w.preview.multi == ["obj:t4"], (w.sel, w.preview.multi)
clic("obj:t4", Qt.ShiftModifier)
assert w.preview.multi == []
clic("obj:t4", Qt.ShiftModifier); clic("obj:t4", Qt.NoModifier)                    # clic simple : sélection à un seul élément
assert w.sel == "obj:t4" and w.preview.multi == []

# un clic simple sur l'aperçu remet la sélection à un seul élément
w.preview.multi = ["obj:t2"]
ev = QMouseEvent(QEvent.MouseButtonPress, QPointF(5, 5), QPointF(5, 5), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
w.preview.mousePressEvent(ev)
assert w.preview.multi == []
print("OK ui_selection_multiple")
