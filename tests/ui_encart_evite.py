"""Encart de texte : case « Le texte évite les images » (décochée par défaut, rien dans le fichier tant qu'elle est décochée)."""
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
t = ws.make_text_object(w.card)
assert "evite" not in t, "un nouvel encart n'évite rien tant que la case n'est pas cochée"
w.card["objets"] = [t]
w.refresh_layers()
w.select("obj:o1")
assert not w.o_evite.isChecked()
w.o_evite.setChecked(True)
assert w.card["objets"][0].get("evite") is True
w.select("obj:o1")                                   # relecture depuis la carte
assert w.o_evite.isChecked()
w.o_evite.setChecked(False)
assert "evite" not in w.card["objets"][0], "décochée : rien dans le fichier"
print("ok ui encart évite")
