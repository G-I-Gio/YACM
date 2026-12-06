"""Section « Marge » de l'onglet Style : héritée ou propre à la carte, épaisseur, couleur automatique ou choisie, sauvegarde dans un style perso."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.interface import MargeCarte
from yacm_app.workspace import Workspace
from yacm_engine import render_card

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
for style in ("evenement_simple", "monstre_parchemin", "piece_couloir"):          # la section existe pour tous les types
    w.action_new(style); w.dirty = False
    assert sum(isinstance(f, MargeCarte) for f in w.panels.fws) == 1, style
w.action_new("evenement_simple"); w.dirty = False
m = next(f for f in w.panels.fws if isinstance(f, MargeCarte))
assert not m.chk.isChecked() and m.spin.value() == 10 and not m.spin.isEnabled() and "Héritée" in m.lbl.text()
assert "marge" not in w.card
m.chk.setChecked(True); app.processEvents()
assert w.card["marge"] == {"px": 10.0, "couleur": "auto"} and m.spin.isEnabled()
m.spin.setValue(25); app.processEvents()
assert w.card["marge"]["px"] == 25.0
assert abs(render_card(w.card, ws.pack, with_report=True)[1].marge[2] - (780 - 50) / 780) < 1e-6
m.couleur = "#ff0000"; m.cb.setCurrentIndex(1); app.processEvents()
assert w.card["marge"] == {"px": 25.0, "couleur": "#ff0000"} and render_card(w.card, ws.pack).pixelColor(2, 2).name() == "#ff0000"
# enregistrer comme style : la marge de la carte devient celle du style
from yacm_engine import styles as sty
obj = sty.save_style(ws.pack, w.card, "Test", "test_marge")
assert obj["marge"] == {"px": 25.0, "couleur": "#ff0000"}, obj.get("marge")
# décocher : retour à l'héritage
m.chk.setChecked(False); app.processEvents()
assert "marge" not in w.card and m.spin.value() == 10
# recharger une carte : l'état de la section suit la carte
w.card["marge"] = {"px": 7}
m.load(w.card)
assert m.chk.isChecked() and m.spin.value() == 7 and m.cb.currentData() == "auto"
print("OK")
