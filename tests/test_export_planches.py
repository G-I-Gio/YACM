"""Export de planches : un deck plus grand que la grille donne autant de planches que nécessaire (DECK_01, DECK_02…)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_app.deck import split_pages, page_name
from yacm_app.dialogs import ExportDialog
from yacm_app.workspace import Workspace

assert [len(p) for p in split_pages(list(range(75)), 70)] == [70, 5] and split_pages([], 70) == []
assert page_name("D.png", 0, 1) == "D.png" and page_name("D.png", 1, 3) == "D_02.png" and page_name("D.png", 0, 120) == "D_001.png"

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ws.create_project("Gros"); ws.open_project("gros")
c = ws.new_card("tresor_classique")
for k in range(7):
    ws.save_card(c, ws.project / f"c{k}.yacmcard")
files = ws.card_files()
assert len(files) == 7
QMessageBox.exec = lambda self: 0
def run(multi, rows=2, cols=3):
    dlg = ExportDialog(ws, files, c, "c0")
    dlg.chk_card.setChecked(False); dlg.chk_all.setChecked(False); dlg.chk_sheet.setChecked(True)
    dlg.sp_rows.setValue(rows); dlg.sp_cols.setValue(cols); dlg.chk_multi.setChecked(multi); dlg.set_profil("libre")
    out = tmp / f"out{int(multi)}{rows}{cols}"
    dlg.ed_dir.setText(str(out)); dlg.custom = True
    return dlg, out
dlg, out = run(False)
assert "ne tiennent pas" in dlg.lbl_warn.text(), "sans l'option : avertissement"
dlg._export(); assert len(list(out.glob("*.png"))) == 1
dlg, out = run(True)
assert "ne tiennent pas" not in dlg.lbl_warn.text() and "2 planches" in dlg.lbl_info.text() and "1 carte(s)" in dlg.lbl_info.text(), dlg.lbl_info.text()
dlg._export()
names = sorted(p.name for p in out.glob("*.png"))
assert len(names) == 2 and names[0].endswith("_01.png") and names[1].endswith("_02.png"), names
assert QImage(str(out / names[0])).width() == 780 * 3 and QImage(str(out / names[1])).height() == 1230 * 2
assert ws.deck()["grille"]["planches_multiples"] is True
dlg, out = run(True, 3, 3)                     # 7 cartes dans 9 emplacements : une seule planche, sans suffixe
dlg._export(); assert len(list(out.glob("*.png"))) == 1 and "_01" not in next(out.glob("*.png")).name
print("OK")
