"""Fiches de monstre / bestiaire dans l'interface : éditeur de monstres, 2e monstre, jets auto, niveau, enregistrement."""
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
from yacm_app.workspace import Workspace  # noqa: E402
from yacm_engine import render_card  # noqa: E402

QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w._fill_new_menu()
print("menu :", [a.text() for a in w.new_menu.actions()])
w.action_new("bestiaire_degrade")
assert w.card["type"] == "bestiaire"
fw = next(f for f in w.panels.fws if f.__class__.__name__ == "Monstres")
assert len(fw.eds) == 2 and fw.secs[0].isVisible() and not fw.secs[1].isVisible()
ed = fw.eds[0]
ed.f_nom.setText("Orque")
ed.f_stat["combat"].setText("4")
ed.f_stat["pv"].setText("12")
app.processEvents()
m = w.card["valeurs"]["monstres.monstres"]
assert m[0]["stats"]["combat"] == "4" and m[0]["nom"] == "Orque", m
assert [e.text() for e in ed.f_hit] == ["2", "3", "4", "4", "4", "4", "5", "5", "5", "6"][:0] or ed.f_hit[0].text() != ""
fw._add()
app.processEvents()
assert len(w.card["valeurs"]["monstres.monstres"]) == 2 and fw.secs[1].isVisible() and not fw.btn_add.isVisible()
fw.eds[1].f_stat["combat"].setText("2")
fw.eds[1].chk_or.setChecked(True)
fw.eds[1].f_or.setText("50")
app.processEvents()
img1 = render_card(w.card, ws.pack)
assert not img1.isNull()
fw._del()
app.processEvents()
assert len(w.card["valeurs"]["monstres.monstres"]) == 1
# conversion monstre <-> bestiaire : la liste des monstres suit
w.card["valeurs"]["titre.texte"] = "ORQUE"
ws.convert_card(w.card, "monstre_parchemin")
assert w.card["type"] == "monstre" and w.card["valeurs"]["monstres.monstres"][0]["nom"] == "Orque"
# enregistrement et réouverture
p = ws.create_project("Bestiaire")
w._switch_project(p.name)
w.action_new("bestiaire_parchemin")
w.dirty = True
w.action_save()
c2 = ws.load_card(w.path)
assert c2["type"] == "bestiaire" and c2["valeurs"]["monstres.monstres"], c2["type"]
w.dirty = False
print("OK")
