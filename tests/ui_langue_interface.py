"""Interface en anglais : la fenêtre, le menu du deck et les fenêtres principales n'affichent plus de français (hors le nom de la langue)."""
import os, re, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QAbstractButton, QApplication, QComboBox, QLabel, QMenu, QTabWidget
app = QApplication([])
from yacm_app import dialog_impression as dlg, ui
from yacm_app.dialogs import ExportDialog, ProjectsDialog, TypesPersoDialog
from yacm_app.workspace import Workspace
from yacm_engine import i18n

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
i18n.setup(ws.lang_dirs(), "en")
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
ws.create_project("Test"); ws.open_project("test")
w.action_new(next(iter(ws.styles)))
app.processEvents()

assert i18n.tr("Enregistrer") == "Save" and i18n.tr("{n} carte(s) modifiée(s)", n=3) == "3 card(s) modified"
FR = re.compile(r"[éèàêçùôîâûœÉÀ]|\\b(le|la|les|des|une|un|du|pour|avec|sur|dans|Nouveau|Ajouter|Fichier|carte|cartes)\\b")
PERMIS = ("Français", "É becomes E")                      # le nom de la langue, et l'exemple de la case « sans accents »
vus = []


def scanne():
    for wd in app.allWidgets():
        t = []
        if isinstance(wd, (QLabel, QAbstractButton)):
            t.append(wd.text())
        if isinstance(wd, QComboBox):
            t += [wd.itemText(i) for i in range(wd.count())]
        if isinstance(wd, QTabWidget):
            t += [wd.tabText(i) for i in range(wd.count())]
        if isinstance(wd, QMenu):
            t += [a.text() for a in wd.actions()]
        t.append(wd.toolTip())
        vus.extend(x for x in t if x and FR.search(x) and not any(p in x for p in PERMIS))
    vus.extend(a.text() for a in w.findChildren(QAction) if a.text() and FR.search(a.text()) and not any(p in a.text() for p in PERMIS))


scanne()
for d in (dlg.ImpressionDialog(ws, w), ExportDialog(ws, ws.card_files(), w.card, "a", w), ProjectsDialog(ws, w), TypesPersoDialog(ws)):
    d.show(); app.processEvents(); scanne()
assert not vus, "texte(s) encore en français :\\n" + "\\n".join(sorted(set(vus)))
print("OK ui_langue_interface")
