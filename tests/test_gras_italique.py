"""Gras + italique sur un texte ajusté : le gras (synthétique si la famille n'a pas de gras-italique) doit se voir."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import render_card

ws = Workspace(user=Path(tempfile.mkdtemp()))
for inst in ("haut", "titre"):
    imgs = {}
    for g, i in ((False, False), (False, True), (True, False), (True, True)):
        c = ws.new_card("tresor_classique")
        c["valeurs"].update({f"{inst}.texte": "TEXTE D'ESSAI", f"{inst}.gras": g, f"{inst}.italique": i})
        render_card(c, ws.pack)
        imgs[(g, i)] = render_card(c, ws.pack)
    keys = list(imgs)
    for a in range(4):
        for b in range(a + 1, 4):
            assert imgs[keys[a]] != imgs[keys[b]], (inst, keys[a], keys[b])
print("OK")
