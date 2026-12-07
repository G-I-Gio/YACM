"""Fenêtre d'impression : zone de profils (application, indicateurs, rétablissement, enregistrement) et mémoire d'impression par deck."""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_app import ui, dialog_impression as dlg, dos_impression as di
from yacm_app.workspace import Workspace
QMessageBox.information = staticmethod(lambda *a, **k: 0)
QMessageBox.warning = staticmethod(lambda *a, **k: 0)

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
w = ui.MainWindow(ws); w.show()
p = ws.create_project("Profils"); ws.open_project(p.name)
ws.save_card(ws.new_card("tresor_classique"), p / "carte1.yacmcard")
di.enregistrer_quantites(ws, p.name, {"carte1.yacmcard": 2})


def ouvrir():
    d = dlg.ImpressionDialog(ws, w); d.show(); app.processEvents(); return d


# départ : le profil par défaut du pack est appliqué, toutes sections à jour
d = ouvrir()
assert d.origines.get("carte") == "wq_papier", d.origines
assert d._dpi() == 600 and d.sp_fond.value() == 2, (d._dpi(), d.sp_fond.value())
assert "✓" in d.lbl_profils.text() and not d.b_profil_retablir.isEnabled(), d.lbl_profils.text()
# modification d'un réglage de la section carte -> « modifié », rétablir activé, puis rétabli
d.cb_dpi.setCurrentIndex(d.cb_dpi.findData(300)); app.processEvents()
assert "(modifié)" in d.lbl_profils.text() and d.b_profil_retablir.isEnabled()
d._retablir_sections(); app.processEvents()
assert d._dpi() == 600 and not d.b_profil_retablir.isEnabled()
# modifier, enregistrer : mémoire du deck, sans écraser les quantités
d.cb_dpi.setCurrentIndex(d.cb_dpi.findData(300)); app.processEvents()
d._memoriser()
assert di.quantites(ws.deck()) == {"carte1.yacmcard": 2}, ws.deck().get("impression")
assert ws.impression_du_deck()[0]["dpi"] == 300
d.close(); d.deleteLater(); app.processEvents()
# réouverture : la mémoire du deck l'emporte, section carte modifiée
d = ouvrir()
assert d._dpi() == 300 and "(modifié)" in d.lbl_profils.text()
d.close(); d.deleteLater(); app.processEvents()
# entrée hostile dans la mémoire du deck : ignorée sans plantage
deck = ws.deck(); deck["impression"]["reglages"] = {"dpi": float("inf"), "taille_mm": "x", "inconnu": 1}; deck["impression"]["origines"] = {"carte": 3, "zzz": "a"}
ws.save_deck(deck)
d = ouvrir(); assert d._dpi() >= 72; d.close(); d.deleteLater(); app.processEvents()
print("OK profils impression lot 3")
