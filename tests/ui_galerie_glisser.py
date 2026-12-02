"""Glisser-déposer dans la galerie : le défilement automatique au bord est régulier (il ne ralentit pas) et s'arrête à la fin du glissement."""
import os, sys, time
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QMimeData, QPointF, Qt, QSize
from PySide6.QtGui import QDragMoveEvent, QDragLeaveEvent, QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QListWidgetItem
app = QApplication([])
from yacm_app.reorder_list import ReorderList

g = ReorderList(); g.setIconSize(QSize(120, 180)); g.setGridSize(QSize(148, 232)); g.resize(520, 600); g.show()
pm = QPixmap(120, 180); pm.fill()
for i in range(300):
    it = QListWidgetItem(QIcon(pm), f"{i + 1}. carte"); it.setSizeHint(QSize(144, 228)); g.addItem(it)
app.processEvents()
assert not g.hasAutoScroll() and g.verticalScrollBar().maximum() > 5000
g._src = 0                                                                     # comme pendant startDrag
sb, mime = g.verticalScrollBar(), QMimeData()

def survole(y):
    e = QDragMoveEvent(QPointF(200, y).toPoint(), Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier)
    g.dragMoveEvent(e)

def attendre(ms):
    t = time.perf_counter()
    while time.perf_counter() - t < ms / 1000:
        app.processEvents()

h = g.viewport().height()
survole(h - 5)                                                                # au bord du bas
vals = []
for _ in range(6):
    attendre(250); vals.append(sb.value())
pas = [b - a for a, b in zip([0] + vals, vals)]
assert pas[0] > 0 and all(p > 0 for p in pas), pas
assert min(pas[1:]) >= 0.7 * max(pas[1:]), f"le défilement ralentit : {pas}"      # régulier, pas de ralentissement progressif
# au milieu de la liste : plus de défilement
survole(h // 2); attendre(200); v = sb.value(); attendre(200)
assert sb.value() == v and not g._minuterie_defile.isActive()
# vers le haut, puis sortie de la liste : arrêt net
survole(5); attendre(300); assert sb.value() < v
g.dragLeaveEvent(QDragLeaveEvent()); v = sb.value(); attendre(200)
assert sb.value() == v and not g._minuterie_defile.isActive() and g._pos_glisse is None
print("OK galerie : défilement régulier pendant le glissement")
