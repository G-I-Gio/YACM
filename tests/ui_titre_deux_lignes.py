"""Titre d'une fiche dans l'interface : champ multiligne, case et seuil de coupure automatique (valeur héritée du pack, retirée si inchangée)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace

QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()
w.action_new("bestiaire_parchemin")
F = lambda path: next(f for f in w.panels.fws if f.ctx.path() == path)
titre = F("titre.texte")
assert titre.__class__.__name__ == "Multiligne"                                           # Entrée = retour à la ligne
titre.edit.setPlainText("1 MAÎTRE NÉCROMANCIEN\n& 2D6 SQUELETTES")
assert w.card["valeurs"]["titre.texte"] == "1 MAÎTRE NÉCROMANCIEN\n& 2D6 SQUELETTES"
case, pct = F("titre.deux_lignes_auto"), F("titre.gain_deux_lignes")
assert case.widget.isChecked() and pct.spin.value() == 15                                   # valeurs du pack
assert "titre.gain_deux_lignes" not in w.card["valeurs"] and "titre.deux_lignes_auto" not in w.card["valeurs"]
pct.spin.setValue(30); assert w.card["valeurs"]["titre.gain_deux_lignes"] == 1.3
pct.spin.setValue(15); assert "titre.gain_deux_lignes" not in w.card["valeurs"]            # retour à la valeur du pack : la carte la suit de nouveau
case.widget.setChecked(False); assert w.card["valeurs"]["titre.deux_lignes_auto"] is False
case.widget.setChecked(True); assert "titre.deux_lignes_auto" not in w.card["valeurs"]
print("ok ui titre deux lignes")
