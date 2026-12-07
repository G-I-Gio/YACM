"""Fenêtre « Export impression », format « Feuilles à plier » : réglages propres au format, aperçu, résumé, PDF écrit, réglages mémorisés."""
import os, subprocess, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from PySide6.QtGui import QColor, QImage
app = QApplication([])
from yacm_app import ui, dialog_impression as dlg
from yacm_app.workspace import Workspace
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ws.set_config("impression", {"format": "imprimeur"})
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()
QMessageBox.information = staticmethod(lambda *a, **k: 0)
QMessageBox.warning = staticmethod(lambda *a, **k: 0)

p = ws.create_project("Recto"); ws.open_project(p.name)
for i, st in enumerate(["tresor_classique", "evenement_simple", "evenement_donjon", "tresor_classique", "evenement_simple"]):
    ws.save_card(ws.new_card(st), p / f"carte{i + 1}.yacmcard")
png = tmp / "pngs"; png.mkdir()
im = QImage(768, 1146, QImage.Format_RGB32); im.fill(QColor("#102030")); im.save(str(png / "dos1.png"))

d = dlg.ImpressionDialog(ws, w)
d.show(); app.processEvents()
d.dos_dossier = str(png); d.cb_src.setCurrentIndex(d.cb_src.findData("png")); app.processEvents()
d.cb_format.setCurrentIndex(d.cb_format.findData("plie")); d.cb_format.activated.emit(d.cb_format.currentIndex()); d._rafraichir_apercu()
# réglages propres au format : sens et écart du pli visibles ; retournement, faces de repères et calage masqués
assert d.g3.isVisible() and d.cb_pli.isVisible() and d.sp_ecart.isVisible() and not d.cb_bord.isVisible()
assert not d.cb_rep_faces.isVisible() and not d.chk_calage.isVisible() and d.chk_reperes.isChecked()
assert "5 carte(s), 2 page(s)" in d.lbl_resume.text() and "4 carte(s) par feuille" in d.lbl_resume.text() and "à plier" in d.lbl_page.text(), (d.lbl_resume.text(), d.lbl_page.text())
h = d.apercu.pixmap().toImage()
d.cb_pli.setCurrentIndex(d.cb_pli.findData("vertical")); QTest.qWait(450)
assert d.apercu.pixmap().toImage() != h, "le sens du pli doit se voir dans l'aperçu"
v = d._valeurs(); assert v["pli"] == "vertical" and v["ecart_pli_mm"] == 0.0
d.sp_ecart.setValue(1.5); QTest.qWait(450); assert d._valeurs()["ecart_pli_mm"] == 1.5
# retour à « feuille » : les réglages d'origine reviennent
d.cb_format.setCurrentIndex(d.cb_format.findData("feuille")); app.processEvents()
assert d.cb_bord.isVisible() and d.cb_rep_faces.isVisible() and not d.cb_pli.isVisible()
d.cb_format.setCurrentIndex(d.cb_format.findData("plie")); d.cb_pli.setCurrentIndex(d.cb_pli.findData("horizontal")); d.sp_ecart.setValue(0); d._rafraichir_apercu()
# PDF
sortie = tmp / "plie.pdf"
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(sortie), ""))
d.exporter()
sortie_pdf = subprocess.run(["pdfinfo", str(sortie)], capture_output=True, text=True).stdout
assert "Pages:           2" in sortie_pdf, sortie_pdf
assert d.ws.config()["impression"]["format"] == "plie" and d.ws.config()["impression"]["pli"] == "horizontal"
# un nouveau dialogue retrouve le format et le sens du pli
d.done(0)
d2 = dlg.ImpressionDialog(ws, w); d2.show(); app.processEvents()
assert d2.cb_format.currentData() == "plie" and d2.cb_pli.currentData() == "horizontal" and d2.cb_pli.isVisible()
d2.done(0)
print("OK ui_impression_plie")
