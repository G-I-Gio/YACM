"""Clic droit sur la barre d'outils : aucun menu (celui de Qt proposait de masquer la barre, sans moyen de la rouvrir)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolBar, QToolButton
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
QTest.qWait(200)
assert w.createPopupMenu() is None
tb = w.findChildren(QToolBar)[0]
assert tb.contextMenuPolicy() == Qt.PreventContextMenu
# un vrai clic droit sur un bouton de la barre ne la masque pas
bouton = next(b for b in tb.findChildren(QToolButton) if b.isVisible())
for cible in (bouton, tb):
    QTest.mouseClick(cible, Qt.RightButton)
    app.sendEvent(cible, QContextMenuEvent(QContextMenuEvent.Mouse, QPoint(5, 5), cible.mapToGlobal(QPoint(5, 5))))
    QTest.qWait(100)
    assert tb.isVisible() and not any(m.isVisible() for m in app.topLevelWidgets() if type(m).__name__ == "QMenu"), cible
print("OK ui_barre_outils_menu")
