"""Bandeau de l'éditeur de type : le fond n'écrase pas les boutons ; « Enregistrer dans le modèle » signale les modifications (●) et confirme l'enregistrement (✓)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog
app = QApplication([])
from yacm_app import ui
from yacm_app.dialogs.types_perso_dialog import TypesPersoDialog
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("tresor_classique")
w.dirty = False
QInputDialog.getText = staticmethod(lambda *a, **k: ("Mon type", True))
dlg = TypesPersoDialog(ws)
dlg.src.setCurrentIndex(dlg.src.findData("equipement"))
dlg._copier()
w.ouvrir_type_en_edition(dlg.cree)
QTest.qWait(300)
assert w.editeur
b = w.b_bandeau_enreg
assert "#bandeau" in w.bandeau.styleSheet() and "QWidget#bandeau" in w.bandeau.styleSheet()      # fond ciblé : pas de fond « descendu » dans les boutons
assert b.objectName() == "accent" and "●" not in b.text() and "à jour" in b.toolTip()

w.dirty = True                                                                                    # une modification : le bouton le dit
w._update_title()
assert b.text().endswith("●") and "pas encore" in b.toolTip(), b.text()

b.click()                                                                                         # enregistrement : confirmation visible
assert not w.dirty and b.text().startswith("✓"), b.text()
assert "Modèle enregistré" in w.status.text()
QTest.qWait(2500)
assert b.text() == "Enregistrer dans le modèle", b.text()                                         # retour à l'état normal, sans point

w.dirty = False
print("OK ui_bandeau_enregistrer")
