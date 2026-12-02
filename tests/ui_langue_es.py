"""Interface en espagnol : la fenêtre s'ouvre, les textes sont traduits et les cartes du deck suivent (langue automatique)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
from yacm_engine import i18n

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
i18n.setup(ws.lang_dirs(), "es")
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
ws.create_project("Test"); ws.open_project("test")
w.action_new(next(iter(ws.styles)))
app.processEvents()


assert i18n.tr("Enregistrer")=="Guardar" and i18n.tr("{n} carte(s) modifiée(s)", n=3)=="3 carta(s) modificada(s)"
assert ws.langue_cartes()=="es"
card=w.card; assert card.get("langue")=="es"
print("lang",card.get("langue"), "OK ui es")
