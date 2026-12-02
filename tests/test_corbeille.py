"""Corbeille des decks : mise à la corbeille, restauration (nom pris), suppression définitive, purge par ancienneté, interface."""
import json, os, sys, tempfile, time
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication.instance() or QApplication([])
from yacm_app.workspace import Workspace
from yacm_app.dialogs import CorbeilleDialog, ProjectsDialog

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
a = ws.create_project("Alpha").name
b = ws.create_project("Beta").name
ws.open_project(b)
ws.save_card(ws.new_card("tresor_classique"), ws.project / "c1.yacmcard")
ws.close_project() if hasattr(ws, "close_project") else None
assert ws.corbeille() == []

# mise à la corbeille : sort des projets, entre dans la corbeille avec nom et nombre de cartes
ws.delete_project(b)
assert not (ws.user / "PROJETS" / b).exists()
c = ws.corbeille()
assert len(c) == 1 and c[0]["slug"] == b and c[0]["cartes"] == 1 and c[0]["nom"]
# restauration : retrouve son nom, et le marqueur disparaît
assert ws.restaurer_projet(c[0]["id"]) == b
assert (ws.user / "PROJETS" / b).is_dir() and not (ws.user / "PROJETS" / b / "corbeille.json").exists() and ws.corbeille() == []
# nom déjà pris : restauré sous un autre nom, sans écraser l'existant
ws.delete_project(a)
ws.create_project("Alpha")
r = ws.restaurer_projet(ws.corbeille()[0]["id"])
assert r != a and (ws.user / "PROJETS" / r).is_dir() and (ws.user / "PROJETS" / a).is_dir()
# deck ouvert : refusé
ws.open_project(b)
try: ws.delete_project(b); raise AssertionError
except ValueError: pass
# identifiants hostiles / inconnus
try: ws.restaurer_projet("../PROJETS"); raise AssertionError
except ValueError: pass
ws.supprimer_definitivement("../PROJETS")
assert (ws.user / "PROJETS").is_dir()
# deux suppressions du même nom dans la même seconde : pas de collision
x = ws.create_project("Doublon").name; ws.delete_project(x)
y = ws.create_project("Doublon").name; ws.delete_project(y)
assert len(ws.corbeille()) == 2
# suppression définitive / vidage
assert ws.vider_corbeille() == 2 and ws.corbeille() == []
# purge : seuls les decks plus vieux que corbeille_jours disparaissent
v = ws.create_project("Vieux").name; ws.delete_project(v)
n = ws.create_project("Neuf").name; ws.delete_project(n)
for d in ws.corbeille():
    if d["slug"] == v:
        m = d["dir"] / "corbeille.json"; j = json.loads(m.read_text("utf-8")); j["supprime"] = time.time() - 40 * 86400; m.write_text(json.dumps(j), "utf-8")
assert ws.purger_corbeille() == 1 and [d["slug"] for d in ws.corbeille()] == [n]
ws.set_config("corbeille_jours", 0)
time.sleep(0.01); assert ws.purger_corbeille() == 1
ws.set_config("corbeille_jours", "n'importe quoi")
n2 = ws.create_project("Neuf2").name; ws.delete_project(n2)
assert ws.purger_corbeille() == 0                                   # valeur invalide → 30 jours
# purge au démarrage
for d in ws.corbeille():
    m = d["dir"] / "corbeille.json"; j = json.loads(m.read_text("utf-8")); j["supprime"] = 0; m.write_text(json.dumps(j), "utf-8")
ws.secours.liberer()
ws2 = Workspace(user=tmp / "u")
assert ws2.corbeille() == []
# marqueur illisible : le deck reste listé et restaurable
z = ws2.create_project("Zed").name; ws2.delete_project(z)
(ws2.corbeille()[0]["dir"] / "corbeille.json").write_text("{pas du json", "utf-8")
rz = ws2.restaurer_projet(ws2.corbeille()[0]["id"])
assert (ws2.user / "PROJETS" / rz).is_dir()

# interface
ws2.delete_project(rz)
dlg = CorbeilleDialog(ws2)
assert dlg.liste.count() == 1 and dlg.b_rest.isEnabled() and dlg.b_vide.isEnabled()
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
dlg._restaurer()
assert dlg.restaure and dlg.liste.count() == 0 and not dlg.b_rest.isEnabled() and not dlg.b_vide.isEnabled()
ws2.delete_project(dlg.restaure)
dlg.remplir(); dlg._supprimer()
assert dlg.liste.count() == 0 and ws2.corbeille() == []
ws2.delete_project(ws2.create_project("Q").name)
dlg.remplir(); dlg._vider()
assert ws2.corbeille() == []
pd = ProjectsDialog(ws2)
assert pd.b_trash.isEnabled()
print("OK")
