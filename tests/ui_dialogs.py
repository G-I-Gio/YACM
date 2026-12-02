"""Boîtes de dialogue (créées sans les exécuter) et menus de la fenêtre principale."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from yacm_app.dialogs import ApplyStyleDialog, ExportDialog, LibraryDialog  # noqa: E402
from yacm_app.ui import MainWindow, apply_theme  # noqa: E402
from yacm_app.workspace import Workspace  # noqa: E402

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
apply_theme(app, tmp / "cache")
w = MainWindow(ws)
w.show()
card = ws.new_card("tresor_classique")
dlg = ApplyStyleDialog(ws, card, None, w)
dlg.cb.setCurrentIndex(dlg.cb.findData("evenement_donjon"))
assert dlg.changes_type()
sid, cats, reset = dlg.result_values()
assert sid == "evenement_donjon" and cats
print("ApplyStyleDialog OK :", sid, sorted(cats))
# « Conserver mes objets » : visible seulement s'il y a des objets, actif seulement avec « Tout réinitialiser »
assert not dlg.chk_objets.isVisibleTo(dlg) and dlg.keep_objects()
card["objets"] = [ws.make_text_object(card)]
d2 = ApplyStyleDialog(ws, card, None, w)
assert d2.chk_objets.isVisibleTo(d2) and not d2.chk_objets.isEnabled() and d2.keep_objects()
d2.r_reset.setChecked(True)
assert d2.chk_objets.isEnabled() and d2.keep_objects()
d2.chk_objets.setChecked(False)
assert not d2.keep_objects()
d2.r_keep.setChecked(True)
assert d2.keep_objects()                                 # sans réinitialisation, les objets ne sont jamais touchés
card["objets"] = []
# avertissements : l'ordre/les verrous modifiés sont toujours remis au style, les autres éléments suivent le choix
card["verrous"]["titre"] = False
d3 = ApplyStyleDialog(ws, card, None, w)
lab = d3._warn_labels["placement"]
assert "remis au style" in lab.text() and "conservés" not in lab.text(), lab.text()   # le verrou modifié est toujours remis au style
d3.r_reset.setChecked(True)
assert "remis au style" in lab.text()
card["verrous"]["titre"] = True
for sub in ("FONDS", "MEDAILLONS", "ILLUSTRATIONS"):
    lib = LibraryDialog(ws, sub, "test", w)
    print("LibraryDialog", sub, len(lib._files), "fichiers")
proj = ws.create_project("Essai")
ws.open_project(proj.name)
ws.save_card(card, ws.project / "a.yacmcard")
ex = ExportDialog(ws, ws.card_files(), card, "a", w)
ex._update()
print("ExportDialog OK, planche :", ex.lbl_info.text())
w._fill_new_menu()
print("menu Nouvelle carte :", [a.text() for a in w.new_menu.actions()])
w.refresh_gallery()
for _ in range(20):
    w._thumb_step()
app.processEvents()
print("miniatures :", len(w._thumbs))
w.dirty = False
print("OK")
