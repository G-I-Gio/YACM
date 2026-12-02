"""P2b-D : planche avec formats mélangés (marges / rogne / tel quel / séparé)."""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])
from yacm_app.deck import export_sheet, group_by_format  # noqa: E402
from yacm_app.dialogs import ExportDialog  # noqa: E402
from yacm_app.workspace import Workspace  # noqa: E402

tmp = Path(tempfile.mkdtemp())
root = tmp / "root"
shutil.copytree(ROOT / "PACKS", root / "PACKS")
t = json.loads((root / "PACKS/warhammer_quest/types/tresor.json").read_text(encoding="utf-8"))
t["id"], t["nom"], t["format"] = "grand", "Grand", [900, 1200]
(root / "PACKS/warhammer_quest/types/grand.json").write_text(json.dumps(t), encoding="utf-8")
ws = Workspace(root=root, user=tmp / "u")
proj = ws.create_project("Mixte")
ws.open_project(proj.name)
sid = next(iter(ws.styles))
for k, typ in enumerate(("tresor", "tresor", "grand")):
    c = ws.new_card(sid)
    c["type"] = typ
    ws.save_card(c, ws.project / f"c{k}.yacmcard")
files = ws.card_files()
g = group_by_format(ws, files)
print({k: len(v) for k, v in g.items()})
assert len(g) == 2 and ws.pack.format_of("grand") == [900, 1200]
for mode, want in (("marges", (768 * 3, 1152)), ("rogne", (768 * 3, 1152)), ("tel_quel", (900 * 3, 1200))):
    r = export_sheet(ws, files, 1, 3, "#000000", False, tmp / f"{mode}.png", mode=mode)
    im = QImage(str(tmp / f"{mode}.png"))
    assert (im.width(), im.height()) == want, (mode, im.width(), im.height())
    print(mode, "OK", want)

# dialogue : choix « séparé »
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
dlg = ExportDialog(ws, files, ws.load_card(files[0]), "c0")
assert len(dlg.groups) == 2 and "formats" in dlg.lbl_warn.text()
dlg.ask_mixed_formats = lambda: "separe"
dlg.chk_card.setChecked(False)
dlg.chk_all.setChecked(False)
dlg.chk_sheet.setChecked(True)
dlg.sp_rows.setValue(1)
dlg.sp_cols.setValue(3)
dlg.ed_dir.setText(str(tmp / "out"))
dlg.custom = True
QMessageBox.exec = lambda self: 0
dlg._export()
out = sorted(p.name for p in (tmp / "out").glob("*.png"))
print(out)
assert len(out) == 2 and any("768x1152" in n for n in out) and any("900x1200" in n for n in out)
print("OK")
