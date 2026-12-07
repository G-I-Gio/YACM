"""Fenêtre « Export impression » : menu Exporter, réglages, appariement, tableau, aperçu, quantités enregistrées, PDF écrit."""
import os, subprocess, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QToolBar, QToolButton
from PySide6.QtGui import QColor, QImage
app = QApplication([])
from yacm_app import ui, dialog_impression as dlg, dos_impression as di
from yacm_app.workspace import Workspace
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ws.set_config("impression", {"format": "imprimeur"})          # réglages de départ de l'utilisateur : le scénario ne part pas du profil par défaut du pack
ws.pack.manifest["export"]["impression"] = {"taille_mm": [60, 90], "fond_perdu_mm": 5, "dpi": 300, "bord_blanc_mm": 4, "coins": "arrondi", "rayon_coin_mm": 3.5}          # le scénario suppose ces réglages (indépendants des défauts du pack)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()

def pages(f):
    return int(next(l for l in subprocess.run(["pdfinfo", str(f)], capture_output=True, text=True).stdout.splitlines() if l.startswith("Pages")).split()[-1])

# menu « Exporter » unique, deux entrées
btn = next(b for b in w.findChild(QToolBar).findChildren(QToolButton) if b.text() == "Exporter")
assert btn.menu() is not None and [a.shortcut().toString() for a in btn.menu().actions()] == ["Ctrl+E", "Ctrl+Shift+E"]
assert not any(b.text() == "Exporter…" for b in w.findChild(QToolBar).findChildren(QToolButton))

# sans projet : message, pas de fenêtre
vu = []
QMessageBox.information = staticmethod(lambda *a, **k: vu.append(a[2]))
QMessageBox.warning = staticmethod(lambda *a, **k: vu.append('ATTENTION ' + a[2]))
w.action_export_impression(); assert vu and "projet" in vu[0]

# deux projets : 3 cartes de recto, 2 dos ; un dossier de 3 PNG
def projet(nom, styles):
    p = ws.create_project(nom); ws.open_project(p.name)
    for i, st in enumerate(styles):
        ws.save_card(ws.new_card(st), p / f"carte{i + 1}.yacmcard")
    return p
pr = projet("Recto", ["tresor_classique", "evenement_simple", "evenement_donjon"])
pd = projet("Dos", ["dos_simple_donjon", "dos_simple_catacombes"])
ws.open_project(pr.name)
png = tmp / "pngs"; png.mkdir()
for i, col in enumerate(("#102030", "#aa0000", "#00aa00")):
    im = QImage(768, 1146, QImage.Format_RGB32); im.fill(QColor(col)); im.save(str(png / f"dos{i + 1}.png"))

d = dlg.ImpressionDialog(ws, w)
d.show(); app.processEvents()
assert d.cb_recto.currentData() is None and "(projet ouvert)" in d.cb_recto.currentText() and d.cb_recto.currentIndex() == 0 and len(d.cartes) == 3 and d.table.rowCount() == 3
assert d.cb_src.currentData() == "sans" and not d.chk_reperes.isChecked() and d.cb_format.currentData() == "imprimeur"
d._rafraichir_apercu()
assert "3 carte(s), 3 page(s)" in d.lbl_resume.text() and not d.g3.isVisible() and d.apercu.pixmap() is not None
assert not d.cb_rep_mode.isEnabled() and not d.cb_rep_faces.isEnabled(), "repères décochés : les listes sont grisées dès l'ouverture"
# sans dos, « verso seulement » retombe sur le recto : la forme des repères se voit dans l'aperçu
d.chk_reperes.setChecked(True); pv = {}
for m in ("tirets", "croix"):
    d.cb_rep_mode.setCurrentIndex(d.cb_rep_mode.findData(m)); QTest.qWait(450); pv[m] = d.apercu.pixmap().toImage()
assert pv["tirets"] != pv["croix"], "sans dos, les repères doivent apparaître sur le recto"
d.chk_reperes.setChecked(False); QTest.qWait(450)
assert d.apercu.pixmap().toImage() != pv["croix"], "case décochée : plus de repères"
d.cb_rep_mode.setCurrentIndex(d.cb_rep_mode.findData("tirets"))

# dos d'un projet : 2 dos pour 3 cartes → à choisir à la main
d.cb_src.setCurrentIndex(d.cb_src.findData("projet")); d.cb_dos_projet.setCurrentIndex(d.cb_dos_projet.findData(pd.name)); assert d.cb_dos_projet.findData(pr.name) == -1; app.processEvents()
assert "3 cartes pour 2 dos" in d.lbl_appar.text() and d.table.cellWidget(0, 2).count() == 4
d.table.cellWidget(2, 2).setCurrentIndex(d.table.cellWidget(2, 2).findData(1)); d._rafraichir_apercu()
assert "6 page(s)" in d.lbl_resume.text()
# un seul dos : appliqué à toutes ; dossier de PNG : par ordre
d.dos_dossier = str(png); d.cb_src.setCurrentIndex(d.cb_src.findData("png")); app.processEvents()
assert d.lbl_appar.text() == "" and [d.table.cellWidget(i, 2).currentData() for i in range(3)] == [0, 1, 2]

# format feuille : repères cochés d'office, 8 cartes par feuille en A4 paysage, versos en miroir
d.cb_format.setCurrentIndex(1); d.cb_format.activated.emit(1); d._rafraichir_apercu()
assert d.g3.isVisible() and d.chk_reperes.isChecked() and "paysage, 8 carte(s) par feuille" in d.lbl_resume.text() and "2 page(s)" in d.lbl_resume.text()
assert d.cb_rep_mode.currentData() == "tirets" and d.cb_rep_faces.currentData() == "verso" and d.cb_rep_mode.isEnabled() and d.cb_rep_faces.isEnabled()
d.chk_reperes.setChecked(False); app.processEvents(); assert not d.cb_rep_mode.isEnabled() and not d.cb_rep_faces.isEnabled()
# l'aperçu change dès qu'on change la forme des repères (et pas seulement la face)
d.chk_reperes.setChecked(True); d.cb_rep_faces.setCurrentIndex(d.cb_rep_faces.findData("recto")); d._rafraichir_apercu()
pix = {}
for m in ("tirets", "croix", "coins"):
    d.cb_rep_mode.setCurrentIndex(d.cb_rep_mode.findData(m)); QTest.qWait(450); pix[m] = d.apercu.pixmap().toImage()
assert pix["tirets"] != pix["croix"] and pix["croix"] != pix["coins"] and pix["tirets"] != pix["coins"], "forme des repères non visible dans l'aperçu"
d.chk_reperes.setChecked(True); d.cb_rep_mode.setCurrentIndex(d.cb_rep_mode.findData("croix")); d.cb_rep_faces.setCurrentIndex(d.cb_rep_faces.findData("les_deux"))
assert d._valeurs()["reperes_mode"] == "croix" and d._valeurs()["reperes_faces"] == "les_deux"
d._aller(1); assert "versos" in d.lbl_page.text()
d.cb_page.setCurrentIndex(d.cb_page.findData("perso")); d.sp_pw.setValue(50); d.sp_ph.setValue(50); d._rafraichir_apercu()
assert "ne tient pas" in d.lbl_resume.text() and not d.btn_export.isEnabled()
d.cb_page.setCurrentIndex(d.cb_page.findData("A4")); d._rafraichir_apercu(); assert d.btn_export.isEnabled()

# quantités et cases : 2 exemplaires de la carte 1, carte 3 décochée
d.table.cellWidget(0, 4).setValue(2); d.table.cellWidget(2, 3).ck.setChecked(False); d._rafraichir_apercu()
assert "3 carte(s)" in d.lbl_resume.text()
# déformation signalée (sans bord blanc ; avec un bord, le visuel n'est jamais déformé)
d.sp_bord.setValue(4.5); d.sp_w.setValue(58); assert d.lbl_defo.text() == ""; d.sp_bord.setValue(0)
d.sp_w.setValue(58); assert d.lbl_defo.text() != ""; d.sp_w.setValue(57.1); assert d.lbl_defo.text() == ""; d.sp_w.setValue(60)     # 780×1230 : rapport 26:41
assert d.cb_coins.currentData() == "arrondi" and d.sp_rayon.isEnabled(); d.cb_coins.setCurrentIndex(0); assert not d.sp_rayon.isEnabled()
d.sp_bord.setValue(4.5); d._rafraichir_apercu(); d._memoriser(); assert d.ws.config()["impression"]["bord_blanc_mm"] == 4.5 and d.ws.config()["impression"]["coins"] == "simple"

# deck lu depuis un fichier .yacmdeck, pour les rectos puis pour les dos
fic = tmp / "dos.yacmdeck"; ws.export_deck_file(fic, "minimal", pd.name)
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(fic), ""))
d.cb_recto.setCurrentIndex(d.cb_recto.findData(d.FICHIER))
assert "(fichier)" in d.cb_recto.currentText() and len(d.cartes) == 2 and d.table.rowCount() == 2 and isinstance(d.cb_recto.currentData(), Path)
assert any("(fichier)" in d.cb_dos_projet.itemText(i) for i in range(d.cb_dos_projet.count())), "proposé aussi pour les dos"
d.cb_src.setCurrentIndex(d.cb_src.findData("projet")); d.cb_dos_projet.setCurrentIndex(d._index_de(d.cb_dos_projet, d.cb_recto.currentData()))
assert len(d.dos) == 2 and d.lbl_appar.text() == "" and [d.table.cellWidget(i, 2).currentData() for i in range(2)] == [0, 1]
d._rafraichir_apercu(); assert d.apercu.pixmap() is not None and d.btn_export.isEnabled()
dossier_tmp = d.cb_recto.currentData(); assert dossier_tmp.is_dir()
# fichier annulé : on revient à la sélection précédente ; fichier d'un autre pack refusé
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
d.cb_recto.setCurrentIndex(d.cb_recto.findData(d.FICHIER)); assert isinstance(d.cb_recto.currentData(), Path)
# retour aux cartes du projet ouvert pour l'export
d.cb_recto.setCurrentIndex(0); d.cb_src.setCurrentIndex(d.cb_src.findData("png")); app.processEvents()
assert len(d.cartes) == 3
for i, p in enumerate(d.cartes): d.table.cellWidget(i, 4).setValue({0: 2}.get(i, 1)); d.table.cellWidget(i, 3).ck.setChecked(i != 2)

# export
sortie = tmp / "out.pdf"
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(sortie), ""))
d.exporter()
assert sortie.exists(), vu[-1] and pages(sortie) == 2
d.cb_format.setCurrentIndex(0); sortie2 = tmp / "imp.pdf"
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(sortie2), ""))
d.exporter()
assert pages(sortie2) == 6   # (1+1+1 cartes → 3 exemplaires, dos par carte)
d.accept()

# quantités enregistrées dans le deck, réglages mémorisés
assert di.quantites(ws.deck()) == {"carte1.yacmcard": 2}, ws.deck().get("impression")
cfg = ws.config()["impression"]
assert cfg["source_dos"] == "png" and cfg["format"] == "imprimeur" and cfg["taille_mm"] == [60.0, 60 * 0 + 90.0]
d2 = dlg.ImpressionDialog(ws, w)
assert d2.cb_src.currentData() == "png" and d2.table.cellWidget(0, 4).value() == 2
d2.reject()
assert not dossier_tmp.exists(), 'dossier temporaire du deck supprimé à la fermeture'
print("OK")

# bord blanc : automatique (un nombre) ou manuel (quatre côtés) ; angles du visuel arrondis
d.cb_bord_mode.setCurrentIndex(d.cb_bord_mode.findData("auto")); d.sp_bord.setValue(4.5); app.processEvents()
assert not d.sp_bord.isHidden() and d.row_cotes.isHidden() and isinstance(d._valeurs()["bord"]["mm"], float)
assert "haut et en bas" in d.lbl_bords.text(), d.lbl_bords.text()
d.cb_bord_mode.setCurrentIndex(d.cb_bord_mode.findData("manuel")); app.processEvents()
assert d.sp_bord.isHidden() and not d.row_cotes.isHidden() and d._valeurs()["bord"]["mm"] == [d.sp_cotes[i].value() for i in range(4)]
d.sp_cotes[1].setValue(6.0); app.processEvents()
assert "haut 6.0" in d.lbl_bords.text(), d.lbl_bords.text()
# symétrique : un bord horizontal (gauche = droite) et un bord vertical (haut = bas)
d.cb_bord_mode.setCurrentIndex(d.cb_bord_mode.findData("symetrique")); d.sp_hv[0].setValue(3.0); d.sp_hv[1].setValue(7.0); app.processEvents()
assert d.sp_bord.isHidden() and d.row_cotes.isHidden() and not d.row_hv.isHidden()
assert d._valeurs()["bord"]["mm"] == [3.0, 7.0, 3.0, 7.0], d._valeurs()["bord"]["mm"]
assert "3.0 mm à gauche et à droite" in d.lbl_bords.text() and "7.0 mm en haut et en bas" in d.lbl_bords.text(), d.lbl_bords.text()
d._memoriser()                                       # le mode et les deux valeurs sont mémorisés
d3 = dlg.ImpressionDialog(ws, w)
assert d3.cb_bord_mode.currentData() == "symetrique" and [sp.value() for sp in d3.sp_hv] == [3.0, 7.0]
d3.reject()
d.cb_bord_mode.setCurrentIndex(d.cb_bord_mode.findData("manuel")); app.processEvents()
assert d.row_hv.isHidden() and not d.row_cotes.isHidden()
assert d._valeurs()["bord"]["visuel_rayon_mm"] == 0.0
d.chk_vrond.setChecked(True); d.sp_vrayon.setValue(3.0); app.processEvents()
assert d._valeurs()["bord"]["visuel_rayon_mm"] == 3.0 and d.sp_vrayon.isEnabled()
d._rafraichir_apercu(); assert d.apercu.pixmap() is not None
print("OK bord manuel")

from yacm_engine import impression as imp
# résolution : valeurs usuelles (dont 800 et 1200 dpi) ou personnalisée, bornée
assert [d.cb_dpi.itemData(i) for i in range(d.cb_dpi.count())] == [150, 300, 600, 800, 1200, 0]
d.cb_dpi.setCurrentIndex(d.cb_dpi.findData(1200)); app.processEvents()
assert d.sp_dpi.isHidden() and d._valeurs()["dpi"] == 1200
d.cb_dpi.setCurrentIndex(d.cb_dpi.findData(0)); d.sp_dpi.setValue(450); app.processEvents()
assert not d.sp_dpi.isHidden() and d._valeurs()["dpi"] == 450
d.sp_dpi.setValue(99999); assert d.sp_dpi.value() == imp.DPI_MAX
d.sp_dpi.setValue(450)
d._memoriser()
d4 = dlg.ImpressionDialog(ws, w)
assert d4.cb_dpi.currentData() == 0 and d4.sp_dpi.value() == 450 and not d4.sp_dpi.isHidden() and d4._valeurs()["dpi"] == 450
d4.reject()
assert imp.borner_dpi(99999) == imp.DPI_MAX and imp.borner_dpi(5) == imp.DPI_MIN and imp.borner_dpi("x") == 300 and imp.borner_dpi(None, 150) == 150
print("OK résolutions")

# traits de coupe prolongés jusqu'aux bords de la page
d.cb_format.setCurrentIndex(d.cb_format.findData("feuille")); d.chk_reperes.setChecked(True); d.chk_prolonger.setChecked(False); app.processEvents()
assert d.chk_prolonger.isEnabled() and not d.chk_prolonger.isHidden() and d._valeurs()["prolonger"] is False
d.chk_prolonger.setChecked(True); app.processEvents()
assert d._valeurs()["prolonger"] is True
d.chk_reperes.setChecked(False); app.processEvents()
assert not d.chk_prolonger.isEnabled()
d.chk_reperes.setChecked(True); d._memoriser()
d5 = dlg.ImpressionDialog(ws, w)
assert d5.chk_prolonger.isChecked(), "option mémorisée"
d5.reject()
d.cb_format.setCurrentIndex(d.cb_format.findData("plie")); app.processEvents()
assert d.f4.isRowVisible(d.chk_prolonger) is False, "sans objet pour les feuilles à plier"
d._rafraichir_apercu()
print("OK traits prolongés (interface)")
