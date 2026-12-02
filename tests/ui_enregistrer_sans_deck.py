"""« Enregistrer » sans deck ouvert : nom du deck, puis choix entre importer dans les projets et rester temporaire."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("tresor_classique")
projets = tmp / "PROJETS"
QInputDialog.getText = staticmethod(lambda *a, **k: ("Mon essai", True))

def choisir(label):
    def fake(self):
        for b in self.buttons():
            if b.text() == label:
                self._clicked = b
        return 0
    QMessageBox.exec = fake
    QMessageBox.clickedButton = lambda self: getattr(self, "_clicked", None)

# 1. rester temporaire : le deck existe en session, rien dans PROJETS
choisir("Rester en session temporaire")
assert ws.project is None and not list(projets.iterdir())
assert w.action_save()
assert ws.session and ws.session["kind"] == "deck" and ws.session["asked"]
assert not list(projets.iterdir()), list(projets.iterdir())
assert w.path and w.path.exists() and ws.deck()["nom"] == "Mon essai"
# la question n'est plus posée pour cette session
QMessageBox.exec = lambda self: (_ for _ in ()).throw(AssertionError("question reposée"))
w.card["valeurs"]["titre.texte"] = "Encore"; w.commit()
assert w.action_save()

# 2. annuler : le deck est refermé, rien n'est enregistré
ws.close_project(); w.path = None
choisir("Annuler")
w.action_new("tresor_classique")
assert not w.action_save() and ws.project is None and not list(projets.iterdir())

# 3. importer dans mes projets
choisir("Importer dans mes projets")
assert w.action_save()
assert ws.session is None and len(list(projets.iterdir())) == 1 and w.path.parent.parent == projets.resolve() or w.path.parent.parent == projets
assert ws.deck()["nom"] == "Mon essai"
w.dirty = False
print("OK")
