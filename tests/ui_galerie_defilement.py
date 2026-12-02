"""Galerie du deck : la position de défilement survit à « Enregistrer / Ignorer » avant de changer de carte ; pas de la molette modéré."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QAbstractItemView, QMessageBox
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.resize(1300, 800); w.show()
p = ws.create_project("Defile"); ws.open_project(p.name)
for k in range(40):
    c = ws.new_card("evenement_donjon"); ws.set_card_title(c, f"Carte {k + 1}"); ws.save_card(c, p / f"c{k:02d}.yacmcard")
w.refresh_gallery()
for _ in range(5): app.processEvents()
sb = w.gallery.verticalScrollBar()
assert sb.maximum() > 600, sb.maximum()

# pas de la molette : un cran = au plus ~ le tiers d'une carte (228 px) ; défilement fluide
assert w.gallery.verticalScrollMode() == QAbstractItemView.ScrollPerPixel
assert sb.singleStep() * 3 <= 80, sb.singleStep()

import time
from PySide6.QtTest import QTest
for choix in (QMessageBox.Save, QMessageBox.Discard):
    w.open_path(p / "c00.yacmcard"); w.dirty = False
    for _ in range(3): app.processEvents()
    sb.setValue(sb.maximum() // 2); app.processEvents()
    pos = sb.value(); assert pos > 200
    w.dirty = True                                           # carte modifiée
    QMessageBox.question = staticmethod(lambda *a, **k: choix)
    vis = [i for i in range(w.gallery.count()) if w.gallery.viewport().rect().contains(w.gallery.visualItemRect(w.gallery.item(i)).center())]
    it = w.gallery.item(vis[len(vis) // 2]); voulu = Path(it.data(Qt.UserRole)).name
    QTest.mouseClick(w.gallery.viewport(), Qt.LeftButton, pos=w.gallery.visualItemRect(it).center())     # vrai clic : fenêtre « Enregistrer ? »
    t = time.time()
    while time.time() - t < 1.0:
        app.processEvents()
    assert abs(sb.value() - pos) <= 2, (choix, pos, sb.value())      # la galerie ne remonte pas (ni ne saute)
    assert w.path.name == voulu
print("ui_galerie_defilement OK")
