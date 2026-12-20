"""Pièces et pouvoirs dans l'interface : menu Nouvelle carte, listes de choix (type, niveau), rendu."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from yacm_app import ui  # noqa: E402
from yacm_app.workspace import Workspace  # noqa: E402
from yacm_engine import render_card  # noqa: E402

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w._fill_new_menu()
print("menu :", [a.text() for a in w.new_menu.actions()])
w.action_new("pouvoir_parchemin")
assert w.card["type"] == "pouvoir"
combos = [f for f in w.panels.fws if f.__class__.__name__ == "Choix" and f.ctx.id == "type"]
assert len(combos) == 1, combos                                   # le type (le texte du bandeau a ses propres choix d'alignement) ; le niveau est un nombre (1 à 99) avec une case « n+ »
nombres = [f for f in w.panels.fws if f.__class__.__name__ == "Nombre" and f.ctx.id == "niveau"]
cases = [f for f in w.panels.fws if f.__class__.__name__ == "Case" and f.ctx.id == "niveau"]
assert len(nombres) == 1 and len(cases) == 1 and nombres[0].spin.maximum() == 99 and nombres[0].spin.minimum() == 1
img0 = render_card(w.card, ws.pack)
combos[0].combo.setCurrentIndex(combos[0].combo.findData("attaque"))
nombres[0].spin.setValue(7)
app.processEvents()
assert w.card["valeurs"]["type.choix"] == "attaque" and w.card["valeurs"]["niveau.niveau"] == 7, w.card["valeurs"]
img7 = render_card(w.card, ws.pack)
cases[0].widget.setChecked(True)
app.processEvents()
assert w.card["valeurs"]["niveau.plus"] is True and render_card(w.card, ws.pack) != img7
nombres[0].spin.setValue(42)
app.processEvents()
assert w.card["valeurs"]["niveau.niveau"] == 42
# pas de texte du haut / du bas, de pastille d'or ni de restriction de classe sur un sort
ids = {f.ctx.id for f in w.panels.fws}
assert {"titre", "flux", "niveau", "type"} <= ids and not {"haut", "bas", "pastille", "restriction", "bordures"} & ids, ids
assert render_card(w.card, ws.pack) != img0
w.dirty = False
w.action_new("piece_couloir")
assert w.card["type"] == "piece" and w.card["valeurs"]["bandeau.image"].endswith("couloir.png")
w.dirty = False
print("OK")
