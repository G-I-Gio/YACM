"""Images : la teinte est facultative (case : décochée = image d'origine) ; « Choisir dans la bibliothèque… » d'un fond ouvre la bibliothèque sans erreur."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.dialogs import LibraryDialog
from yacm_app.workspace import Workspace
from yacm_engine.styles import type_of_style

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
png = tmp / "i.png"
QImage(80, 40, QImage.Format_ARGB32).save(str(png))
nid = ws.dupliquer_type("equipement", "Essai teinte")
logo = ws.ajouter_element(nid, "image_fixe", {"nom": "Logo", "image": str(png)})
cadre = ws.ajouter_element(nid, "image_plein_cadre", {"nom": "Cadre", "image": str(png)})
fond = ws.ajouter_element(nid, "fond", {"nom": "Fond 2"})
sid = next(i for i, s in ws.pack.styles.items() if type_of_style(ws.pack, s) == nid)
w = ui.MainWindow(ws)
w.show()
w.dirty = False
w.action_new(sid)

for iid in (logo, cadre):
    fw = next(f for f in w.panels.fws if f.ctx.id == iid and f.ctx.spec.get("cle") == "teinte")
    assert not fw.chk.isChecked() and not fw.btn.isEnabled(), iid                  # pas de teinte au départ
    fw.chk.setChecked(True)
    assert w.card["valeurs"][f"{iid}.teinte"]["type"] == "couleur" and fw.btn.isEnabled()
    fw.chk.setChecked(False)                                                       # retour à l'image d'origine
    assert w.card["valeurs"][f"{iid}.teinte"] is None, iid

fw = next(f for f in w.panels.fws if f.ctx.id == fond)
LibraryDialog.exec = lambda self: 0
fw._library()                                                                      # ne doit pas lever d'exception
print("OK ui_image_teinte")
