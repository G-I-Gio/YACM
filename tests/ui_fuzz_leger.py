"""Robustesse de l'interface : actions aléatoires (clics, listes, cases, nombres, texte) sur la fenêtre principale, borné en temps.
Aucune exception ne doit s'échapper d'un slot Qt ; reproductible (graine affichée, YACM_FUZZ_SEED pour rejouer)."""
import faulthandler, signal
faulthandler.register(signal.SIGUSR1, all_threads=False)
import os, random, sys, tempfile, time, traceback
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import (QApplication, QAbstractButton, QComboBox, QDialog, QFileDialog, QLineEdit, QMenu, QMessageBox, QPlainTextEdit,
                               QAbstractSpinBox, QWidget, QInputDialog, QColorDialog, QFontDialog)
app = QApplication([])
from yacm_app.ui import MainWindow, apply_theme
from yacm_app.workspace import Workspace

seed = int(os.environ.get("YACM_FUZZ_SEED", random.randrange(1_000_000)))
LIMITE = float(os.environ.get("YACM_FUZZ_SECONDES", "20"))
rng = random.Random(seed)
print("graine :", seed)

# plus aucune fenêtre modale réelle : tout est refusé / annulé immédiatement
QMessageBox.exec = lambda self: QMessageBox.Cancel
for nom in ("warning", "question", "information", "critical"):
    setattr(QMessageBox, nom, staticmethod(lambda *a, **k: QMessageBox.No))
QDialog.exec = lambda self: QDialog.Rejected
QDialog.open = lambda self, *a: None
QMenu.exec = lambda self, *a, **k: None
QMenu.popup = lambda self, *a, **k: None
for nom in ("getOpenFileName", "getSaveFileName", "getExistingDirectory", "getOpenFileNames"):
    setattr(QFileDialog, nom, staticmethod(lambda *a, **k: ("", "") if "Name" in nom else ""))

QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))
QInputDialog.getInt = staticmethod(lambda *a, **k: (0, False))
QInputDialog.getDouble = staticmethod(lambda *a, **k: (0.0, False))
QColorDialog.getColor = staticmethod(lambda *a, **k: __import__("PySide6.QtGui", fromlist=["QColor"]).QColor())
QFontDialog.getFont = staticmethod(lambda *a, **k: (None, False))
erreurs = []
def hook(t, v, tb):
    erreurs.append("".join(traceback.format_exception(t, v, tb)))
sys.excepthook = hook

from PySide6.QtCore import QTimer
def _debloquer():
    """Filet : tout menu contextuel ou fenêtre modale réellement ouverts sont fermés aussitôt (la boucle d'événements imbriquée repart)."""
    for w_ in (app.activePopupWidget(), app.activeModalWidget()):
        if w_ is not None:
            w_.close() if not isinstance(w_, QDialog) else w_.reject()
_wd = QTimer(); _wd.setInterval(50); _wd.timeout.connect(_debloquer); _wd.start()

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
apply_theme(app, tmp / "cache")
w = MainWindow(ws)
w.show()
app.processEvents()

DANGER = ("quitter", "fermer", "exit", "close")
def candidats():
    out = []
    for c in w.findChildren(QWidget):
        if not c.isVisible() or not c.isEnabled():
            continue
        if isinstance(c, (QAbstractButton, QComboBox, QAbstractSpinBox, QLineEdit, QPlainTextEdit)):
            t = (getattr(c, "text", lambda: "")() if isinstance(c, QAbstractButton) else "") or ""
            if any(d in t.lower() for d in DANGER):
                continue
            out.append(c)
    return out

def agir(c):
    if isinstance(c, QAbstractButton):
        c.click()
    elif isinstance(c, QComboBox) and c.count():
        c.setCurrentIndex(rng.randrange(c.count()))
    elif isinstance(c, QAbstractSpinBox):
        if hasattr(c, "minimum") and hasattr(c, "maximum"):
            lo, hi = c.minimum(), c.maximum()
            c.setValue(lo if rng.random() < .2 else hi if rng.random() < .2 else type(lo)(rng.uniform(float(lo), min(float(hi), float(lo) + 2000))))
    elif isinstance(c, QLineEdit):
        c.setText(rng.choice(["", "x", "ÉCLAIR " * 20, "{}[]\"'\\", "0"]))
    elif isinstance(c, QPlainTextEdit):
        c.setPlainText(rng.choice(["", "a\nb\nc", "TEXTE " * 80, "<b>x</b>"]))

t0 = time.time(); n = 0
while time.time() - t0 < LIMITE:
    cs = candidats()
    if not cs:
        break
    c = rng.choice(cs)
    try:
        agir(c)
    except RuntimeError:
        pass                                                      # widget détruit entre-temps : normal
    n += 1
    if n % 5 == 0:
        app.processEvents()
        if w.card is not None and rng.random() < .3:
            try:
                w._do_render()
            except Exception:
                erreurs.append(traceback.format_exc())
app.processEvents()
print(n, "actions en", round(time.time() - t0), "s,", len(erreurs), "erreur(s)")
if erreurs:
    print(erreurs[0][-2500:])
    sys.exit(1)
print("ok fuzz léger")
os._exit(0)
