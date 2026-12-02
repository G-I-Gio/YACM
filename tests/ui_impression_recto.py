"""Export impression : « Identique au recto » (cartes sans dos propre) — source globale, bouton rapide, choix par carte, trois formats, un seul rendu par carte."""
import os, re, subprocess, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from PySide6.QtGui import QColor, QImage
app = QApplication([])
from yacm_app import ui, dialog_impression as dlg, dos_impression as di
from yacm_engine import impression as imp, mise_en_page as mp
from yacm_app.workspace import Workspace

# appariement et clé de verso (sans interface)
assert di.apparier(3, 0, True) == {"dos": [di.RECTO] * 3, "auto": True} and di.apparier(3, 2, True)["auto"] is True
assert di.apparier(3, 0) == {"dos": [None] * 3, "auto": True}                                  # inchangé sans l'option
assert di.cle_verso(4, di.RECTO, False) == "r4" and di.cle_verso(4, 1, True) == "d1" and di.cle_verso(4, None, True) is None and di.cle_verso(4, 1, False) is None

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()
QMessageBox.information = staticmethod(lambda *a, **k: 0)
QMessageBox.warning = staticmethod(lambda *a, **k: 0)
p = ws.create_project("Recto"); ws.open_project(p.name)
for i, st in enumerate(["tresor_classique", "evenement_simple", "evenement_donjon"]):
    ws.save_card(ws.new_card(st), p / f"carte{i + 1}.yacmcard")
png = tmp / "pngs"; png.mkdir()
im = QImage(768, 1146, QImage.Format_RGB32); im.fill(QColor("#102030")); im.save(str(png / "dos1.png"))

d = dlg.ImpressionDialog(ws, w); d.show(); app.processEvents()
assert d.cb_src.findData("recto") >= 0 and d.b_tout_recto.isVisible()
assert [d.table.cellWidget(i, 2).currentData() for i in range(3)] == [None] * 3              # par défaut : sans dos, comme avant
assert d.table.cellWidget(0, 2).findData(di.RECTO) == 1                                       # entrée « Identique au recto » dans chaque liste

# bouton rapide : toutes les cartes en recto identique, même sans source de dos
d.b_tout_recto.click(); app.processEvents()
assert [d.table.cellWidget(i, 2).currentData() for i in range(3)] == [di.RECTO] * 3
assert d._sequence() == [("r0", "r0"), ("r1", "r1"), ("r2", "r2")], d._sequence()
# source globale : même résultat, aussi après avoir remis « sans »
d._recharger(); assert [d.table.cellWidget(i, 2).currentData() for i in range(3)] == [None] * 3
d.cb_src.setCurrentIndex(d.cb_src.findData("recto")); app.processEvents()
assert [d.table.cellWidget(i, 2).currentData() for i in range(3)] == [di.RECTO] * 3 and d.lbl_appar.text() == ""

# un seul rendu par carte : le verso réutilise l'image du recto
rendus = []
vrai = imp.rendre_pour_impression
imp.rendre_pour_impression = lambda *a, **k: (rendus.append(1), vrai(*a, **k))[1]
v = d._valeurs()
for fmt in ("imprimeur", "feuille", "plie"):
    d.cb_format.setCurrentIndex(d.cb_format.findData(fmt)); d.cb_format.activated.emit(d.cb_format.currentIndex()); app.processEvents()
    rendus.clear()
    pc, g, pages, items, axe = d._forme(d._valeurs(), 50)
    assert pages and all(r == vv for r, vv in items), (fmt, items)
    cache = mp.Cache(d._image(d._valeurs(), 50), 12)
    for pg in pages:
        for case in pg["cases"]:
            cache(case[0])
    cotes = {pg["cote"] for pg in pages}
    assert cotes == ({"plie"} if fmt == "plie" else {"recto", "verso"}), (fmt, cotes)
    assert len(rendus) == 3, (fmt, len(rendus))                                                  # 3 cartes = 3 rendus, recto et verso confondus
imp.rendre_pour_impression = vrai

# mélange : carte 1 avec un dos PNG, les autres identiques au recto
d.dos_dossier = str(png); d.cb_src.setCurrentIndex(d.cb_src.findData("png")); app.processEvents()
assert [d.table.cellWidget(i, 2).currentData() for i in range(3)] == [0] * 3                  # un seul PNG : pour toutes
for i in (1, 2):
    cb = d.table.cellWidget(i, 2); cb.setCurrentIndex(cb.findData(di.RECTO))
assert d._sequence() == [("r0", "d0"), ("r1", "r1"), ("r2", "r2")], d._sequence()

# PDF réel : imprimeur = recto puis verso pour chaque carte
d.cb_format.setCurrentIndex(d.cb_format.findData("imprimeur")); d.chk_reperes.setChecked(False); app.processEvents()      # sans repères (posés sur le verso par défaut)
sortie = tmp / "recto.pdf"
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(sortie), ""))
d.exporter()
info = subprocess.run(["pdfinfo", str(sortie)], capture_output=True, text=True).stdout
assert re.search(r"Pages:\s+6\b", info), info
# verso = recto : les pages 3 (recto de la carte 2) et 4 (son verso) sont identiques ; la page 2 (dos PNG) est différente de la page 1
def page(n):
    subprocess.run(["pdftoppm", "-r", "20", "-f", str(n), "-l", str(n), "-png", str(sortie), str(tmp / f"pg{n}")], check=True)
    return next(tmp.glob(f"pg{n}-*.png")).read_bytes()
assert page(3) == page(4) and page(1) != page(2)
# le choix est mémorisé
d.cb_src.setCurrentIndex(d.cb_src.findData("recto")); d.accept()
assert ws.config()["impression"]["source_dos"] == "recto"
d2 = dlg.ImpressionDialog(ws, w); assert d2.cb_src.currentData() == "recto"
print("OK impression : recto identique")
