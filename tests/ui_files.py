"""P2b-C : ouverture/enregistrement de fichiers .yacmcard/.yacmdeck, pack embarqué, changement de pack."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])
from yacm_app import ui  # noqa: E402
from yacm_app.dialogs import PackDialog, SaveOptionsDialog  # noqa: E402
from yacm_app.workspace import Workspace  # noqa: E402

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
QMessageBox.warning = staticmethod(lambda *a, **k: print("  [warning]", a[1:3]) or QMessageBox.Ok)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)

# dialogues
d = PackDialog(ws, w)
assert d.lst.count() >= 1
d._ok()
assert d.chosen == ws.pack.id
so = SaveOptionsDialog(ws, "t", w)
assert so.choice() in ("aucun", "complet", "minimal")

# copie avec pack complet, puis réouverture quand le pack est installé
card = w.card
f = tmp / "copie.yacmcard"
ws.write_copy(card, f, "complet")
w.open_any(f)
assert not w.dirty and w.card.get("pack") == ws.pack.id
assert ws.session and ws.session["kind"] == "card"
print("ouverture copie OK")

# deck
w._switch_project(ws.create_project('Essai').name)
w.dirty = True
w.action_save()
dk = tmp / "deck.yacmdeck"
n = ws.export_deck_file(dk, "complet")
w.open_any(dk)
assert ws.session and ws.session["kind"] == "deck" and ws.project.parent == ws.user / "TEMP", ws.project
assert not (ws.user / "PROJETS" / "deck").exists(), "ouvrir ne doit rien importer"
print("deck ouvert en session :", ws.deck()["nom"], n, "carte(s)")

# changement de pack (même pack) + reset
w._reset_for_pack()
assert w.card is not None
w.dirty = False
print("OK")
