"""Un dégradé modifié depuis la bibliothèque ou la fenêtre de gestion : la carte ouverte et la galerie se mettent à jour sans changer de carte."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import dialogs, ui
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
w = ui.MainWindow(ws); w.show()
p = ws.create_project("T"); ws.open_project(p.name)
S1 = [{"pos": 0, "couleur": "#aa0000"}, {"pos": 1, "couleur": "#00aa00"}]
did = ws.save_degrade({"stops": S1}, "Mon dégradé")
card = ws.new_card("evenement_simple"); card["valeurs"]["titre.peinture"] = ws.peinture_degrade(did)
path = p / "c1.yacmcard"; ws.save_card(card, path)
w._load_into_ui(ws.load_card(path), path)
w.refresh_gallery()
assert w.card["valeurs"]["titre.peinture"]["stops"][1]["couleur"] == "#00aa00"

d = dialogs.GradientDialog(ws, ws.peinture_degrade(did), w, mode="bibliotheque", cible_id=did)
d.stops[1]["couleur"] = "#123456"; d.accept()
assert w.card["valeurs"]["titre.peinture"]["stops"][1]["couleur"] == "#123456", "la carte ouverte a suivi, sans changer de carte"
assert w.card["valeurs"]["titre.peinture"]["ref"] == did
d.deleteLater(); w.close(); app.processEvents()
print("OK propagation fenêtre")
