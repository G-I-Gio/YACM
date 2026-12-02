"""Bibliothèque de projets : liste, vignettes, renommer, dupliquer, exporter, supprimer, ouvrir / nouveau / importer."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_app import ui
from yacm_app.dialogs import ProjectsDialog
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
# deux projets réels (exemples promus) + un projet vide
for slug, _ in ws.examples()[:2]:
    ws.start_example_session(slug)
    ws.promote_session(slug)
ws.close_project()
ws.create_project("Vide")
ws.close_project()

infos = ws.project_infos()
assert len(infos) == 3 and all(i["compatible"] for i in infos), infos
vide = next(i for i in infos if i["nom"] == "Vide")
assert vide["cartes"] == 0 and vide["premiere"] is None
full = next(i for i in infos if i["cartes"] > 0)
assert full["pack"] == "warhammer_quest" and full["version"], full

# duplication / renommage / export / suppression côté Workspace
new = ws.duplicate_project(full["slug"])
assert next(i for i in ws.project_infos() if i["slug"] == new)["cartes"] == full["cartes"]
ws.rename_project_slug(new, "Copie renommée")
assert any(i["nom"] == "Copie renommée" for i in ws.project_infos())
out = tmp / "x.yacmdeck"
assert ws.export_deck_file(out, "minimal", slug=new) == full["cartes"] and out.exists()
ws.delete_project(new)
assert not any(i["slug"] == new for i in ws.project_infos())

# la boîte : vignettes, filtre, actions
d = ProjectsDialog(ws, w)
assert d.grid.count() == 3
for _ in range(400):
    app.processEvents()
    if not d._queue:
        break
icons = [not d.grid.item(i).icon().isNull() for i in range(d.grid.count())]
assert all(icons)
d.search.setText("vid")
assert sum(not d.grid.item(i).isHidden() for i in range(d.grid.count())) == 1
d.search.setText("")
for i in range(d.grid.count()):
    if d.grid.item(i).data(0x100) == full["slug"]:
        d.grid.setCurrentRow(i)
d._open(d.grid.currentItem())
assert d.action == ("open", full["slug"])

# ouverture via la fenêtre principale
def pick(dlg_action):
    orig = ProjectsDialog.exec
    def fake(self):
        self.action = dlg_action
        return 1
    ProjectsDialog.exec = fake
    try:
        w.action_projects()
    finally:
        ProjectsDialog.exec = orig
pick(("open", full["slug"]))
assert ws.project is not None and ws.project.name == full["slug"]
# le deck ouvert ne peut pas être supprimé
d2 = ProjectsDialog(ws, w)
d2.populate(full["slug"])
assert not d2.b_del.isEnabled()
try:
    ws.delete_project(full["slug"]); raise SystemExit("suppression du deck ouvert acceptée")
except ValueError:
    pass
# suppression confirmée d'un autre deck
d2.populate(vide["slug"])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
d2._delete()
assert not any(i["slug"] == vide["slug"] for i in ws.project_infos())
assert any(c["slug"] == vide["slug"] for c in ws.corbeille())            # à la corbeille, pas détruit
# import depuis la bibliothèque : permanent, puis proposition d'ouvrir
n0 = len(ws.project_infos())
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
w._import_into_library(out)
assert len(ws.project_infos()) == n0 + 1 and ws.project.name == full["slug"]
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
w._import_into_library(out)
assert len(ws.project_infos()) == n0 + 2 and ws.project.name != full["slug"]
print("OK")
