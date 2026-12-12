"""« Enregistrer sous… » : bouton à flèche (carte / projet), pack minimal par défaut, cible retenue, rien n'est écrit dans le projet."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QFileDialog, QDialog, QLabel
app = QApplication([])
from yacm_app import ui, dialogs
from yacm_app.workspace import Workspace
from yacm_engine import fichiers
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()
ws.create_project("p"); ws.open_project("p"); w.refresh_gallery()
w.action_new("tresor_classique"); w.card["valeurs"]["titre.texte"] = "A"; w.commit(); w.action_save()
avant = sorted((str(f), f.stat().st_mtime_ns) for f in ws.project.rglob("*"))

# la boîte propose « minimal » par défaut, avec la précision sur les images
d = dialogs.SaveOptionsDialog(ws, "t", w)
assert d.radios["minimal"].isChecked() and not d.radios["complet"].isChecked()
textes = " ".join(l.text() for l in d.findChildren(QLabel))
assert "images qu'elles utilisent" in textes

# bug critique : les deux questions sont indépendantes (une case de chaque groupe cochée à la fois), y compris après des clics
d2 = dialogs.SaveOptionsDialog(ws, "t", w, cible="carte")
d2.cibles["projet"].click(); d2.radios["complet"].click()
assert d2.cible_choisie() == "projet" and d2.choice() == "complet", (d2.cible_choisie(), d2.choice())
assert d2.cibles["projet"].isChecked() and d2.radios["complet"].isChecked() and not d2.cibles["carte"].isChecked() and not d2.radios["minimal"].isChecked()
d2.cibles["carte"].click(); d2.radios["minimal"].click()
assert d2.cible_choisie() == "carte" and d2.choice() == "minimal"
assert d2.radios["complet"].isChecked() is False and d2.cibles["projet"].isChecked() is False
ws.set_config("embarque", "minimal")

# plus de bouton dédié dans la barre d'outils : seulement le menu Fichier (Ctrl+Shift+S)
assert w.act_save_as.text() == "Enregistrer sous…" and w.act_save_as.shortcut().toString() == "Ctrl+Shift+S"
from PySide6.QtWidgets import QToolBar, QToolButton
assert not any("sous" in b.text() for b in w.findChild(QToolBar).findChildren(QToolButton))

def choisir(nom):
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(tmp / nom), ""))
vu = {}
def exec_(self):
    vu["cible"] = self.cible_choisie(); vu["niveau"] = self.choice(); vu["radios"] = {k: r.isEnabled() for k, r in self.cibles.items()}
    if "forcer" in vu:
        self.cibles[vu["forcer"]].setChecked(True)
    return QDialog.Accepted
dialogs.SaveOptionsDialog.exec = exec_
# 1re fois : carte par défaut, minimal
choisir("c1.yacmcard"); w.act_save_as.trigger()
assert vu["cible"] == "carte" and vu["niveau"] == "minimal" and all(vu["radios"].values())
assert fichiers.read(tmp / "c1.yacmcard")["embarque"] == "minimal"
# on choisit « projet » dans la fenêtre : fichier .yacmdeck, cible retenue pour la fois suivante
vu["forcer"] = "projet"; choisir("p1.yacmdeck"); w.action_save_as()
assert (tmp / "p1.yacmdeck").exists() and ws.config()["enregistrer_sous"] == "projet"
del vu["forcer"]; choisir("p2.yacmdeck"); w.action_save_as()
assert vu["cible"] == "projet" and (tmp / "p2.yacmdeck").exists()
assert sorted((str(f), f.stat().st_mtime_ns) for f in ws.project.rglob("*")) == avant, "le projet ne doit pas changer"
# sans projet ouvert : « projet » grisé, carte seule
w.action_close()
choisir("c3.yacmcard"); w.action_save_as()
assert vu["radios"]["projet"] is False and vu["cible"] == "carte"
print("OK")
