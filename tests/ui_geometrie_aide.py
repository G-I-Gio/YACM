"""Géométrie mémorisée (fenêtre principale et dialogues), menus « Gérer » et « Aide », « Dupliquer la carte » dans la flèche de Nouvelle carte."""
import os, sys, tempfile, json
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox, QToolBar, QToolButton
app = QApplication([])
from yacm_app import geometrie, ui
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
w = ui.MainWindow(ws); w.show()

# 1. les menus de la barre d'outils
tb = w.findChild(QToolBar)
boutons = {b.text(): b for b in tb.findChildren(QToolButton) if b.text()}
gerer = [a.text() for a in boutons["Gérer"].menu().actions()]
assert gerer == ["Changer de pack…", "Types personnels…", "Collections…", "Dégradés et couleurs…", "Profils d'impression…"], gerer
aide = [a.text() for a in boutons["Aide"].menu().actions() if not a.isSeparator()]
assert aide == ["Documentation", "Glossaire", "Menus et raccourcis clavier", "Exporter un diagnostic…", "À propos de YACM…"], aide
assert next(a for a in boutons["Aide"].menu().actions() if a.text() == "Documentation").shortcut().toString() == "F1"
w.new_menu.aboutToShow.emit()
assert w.new_menu.actions()[-1] is w.act_duplicate and w.act_duplicate.shortcut().toString() == "Ctrl+D"
tout = [t.text() for b in tb.findChildren(QToolButton) for t in [b] if t.text()]
assert tout.index("Fichier") < tout.index("Gérer") < tout.index("Extensions") and tout[-1] == "Aide", tout

# 2. l'aide ouvre la page de la documentation (ou prévient si le dossier manque)
ouverts = []
QDesktopServices.openUrl = staticmethod(lambda u: (ouverts.append(u.toLocalFile()), True)[1])
w.action_aide("glossaire.md")
assert ouverts and ouverts[-1].replace("\\", "/").endswith("docs/glossaire.md"), ouverts
vus = []
QMessageBox.information = staticmethod(lambda *a, **k: vus.append(a[2]))
w.action_aide("page_absente.md")
assert vus and "introuvable" in vus[0] and len(ouverts) == 1

# 3. la géométrie d'un dialogue redimensionnable est mémorisée à la fermeture puis restaurée
class D(QDialog):
    pass
d = D(); d.resize(700, 500); d.show(); d.move(120, 90)
d.resize(777, 555); d.hide()
g = geometrie.lire(ws, "D")
assert g and (g["w"], g["h"]) == (777, 555), g
d2 = D(); d2.resize(300, 200); d2.show()
assert (d2.width(), d2.height()) == (777, 555), (d2.width(), d2.height())
d2.hide()

# 4. dialogue à taille fixe, fenêtre système : pas suivis
class Fixe(QDialog):
    pass
f = Fixe(); f.setFixedSize(321, 222); f.show(); f.hide()
assert geometrie.lire(ws, "Fixe") is None
assert geometrie.lire(ws, "QMessageBox") is None

# 5. valeurs illisibles ou hors écran : ignorées sans erreur
cfg = ws.config()
ws.set_config("fenetres", {"D": {"x": "a", "y": 1, "w": 5, "h": 5}, "E": {"x": 99999, "y": 99999, "w": 640, "h": 480, "max": False}})
assert geometrie.lire(ws, "D") is None
class E(QDialog):
    pass
e = E(); e.resize(200, 150); e.show()
assert 100 < e.width() <= 3000 and e.isVisible()
e.hide()

# 6. la fenêtre principale mémorise à la fermeture
from PySide6.QtGui import QGuiApplication
libre = QGuiApplication.primaryScreen().availableGeometry()
L, H = libre.width() - 60, libre.height() - 60                         # une taille qui tient sur l'écran de test
w.resize(L, H)
geometrie.memoriser(w, ws, "principale")
g = geometrie.lire(ws, "principale")
assert (g["w"], g["h"]) == (w.width(), w.height()), g
w2 = ui.MainWindow(ws); w2.show()
attendu = (max(min(g["w"], libre.width()), w2.minimumWidth()), max(min(g["h"], libre.height()), w2.minimumHeight()))     # restaurée, limitée à l'écran et au minimum de la fenêtre (qui dépend de la mise en page)
assert (w2.width(), w2.height()) == attendu, (w2.width(), w2.height(), attendu, g)
assert json.loads((tmp / "config.json").read_text(encoding="utf-8"))["fenetres"]["principale"]["w"] == w.width()
print("OK ui_geometrie_aide")
