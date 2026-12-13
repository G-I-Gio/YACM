"""Bibliothèque d'images : la fabrication des miniatures est bornée dans le temps par passage et s'arrête quand la fenêtre se ferme (sinon elle bloquait l'interface en arrière-plan)."""
import os, sys, tempfile, time
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.dialogs import LibraryDialog
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
for i in range(12):
    img = QImage(64, 64, QImage.Format_ARGB32)
    img.fill(QColor(i * 20, 50, 90))
    ws.import_qimage(img, f"test{i}")

dlg = LibraryDialog(ws, ws.dossier_images(), "t")
n0 = len(dlg._queue)
assert n0 >= 12 and dlg.timer.isActive(), (n0, dlg.timer.isActive())

# une passe ne dépasse pas ~15 ms : avec 40 ms par miniature, elle en fait une (jamais zéro) et laisse le reste pour la passe suivante
faites = []
dlg._thumb_for = lambda rel: (time.sleep(0.04), faites.append(rel), None)[2]
avant = len(dlg._queue)
dlg._load_chunk()
assert len(faites) == 1 and len(dlg._queue) == avant - 1, (len(faites), avant, len(dlg._queue))
assert dlg.timer.isActive()                                   # il en reste : la file continue

# fenêtre fermée : plus rien à fabriquer, plus de minuteur
dlg.accept()
assert not dlg._queue and not dlg.timer.isActive()

# file vidée normalement : le minuteur s'arrête
d2 = LibraryDialog(ws, ws.dossier_images(), "t")
d2._thumb_for = lambda rel: None
for _ in range(200):
    d2._load_chunk()
    if not d2._queue:
        break
assert not d2._queue and not d2.timer.isActive()
print("OK ui_bibliotheque_miniatures")
