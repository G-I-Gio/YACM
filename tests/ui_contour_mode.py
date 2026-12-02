"""POC : réglage « Contour » (mode du texte autour d'une image) de l'onglet Calques."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("tresor_classique")
w.card["objets"] = [ws.make_image_object(w.card, "x.png")]
w.refresh_layers()
w.select("obj:o1")
cb = w.cb_contour_mode
assert [cb.itemData(i) for i in range(cb.count())] == ["auto", "dessous", "cote", "gauche", "droite", "deux"]
assert w.chk_contour.isChecked() and cb.isEnabled()          # une image contourne par défaut
w.chk_contour.setChecked(False)
assert not cb.isEnabled(), "réglage grisé tant que le texte ne contourne pas l'objet"
w.chk_contour.setChecked(True)
assert cb.isEnabled() and cb.currentData() == "auto" and "contour_mode" not in w.card["objets"][0]
cb.setCurrentIndex(cb.findData("deux"))
assert w.card["objets"][0]["contour_mode"] == "deux"
w.select("obj:o1")                                   # relecture depuis la carte
assert cb.currentData() == "deux"
cb.setCurrentIndex(cb.findData("auto"))
assert "contour_mode" not in w.card["objets"][0], "auto : rien dans le fichier"
w.chk_contour.setChecked(False)
assert not cb.isEnabled()
print("ok ui contour mode")
