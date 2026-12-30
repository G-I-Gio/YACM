"""Menu Fichier allégé : trois blocs, Enregistrer la carte (Ctrl+S) puis Enregistrer le projet, opérations rares sous « Avancé »."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QToolButton, QToolBar
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
tmp = Path(tempfile.mkdtemp())
w = ui.MainWindow(Workspace(user=tmp)); w.show()
assert w.act_save.text() == "Enregistrer le projet" and not w.act_save.shortcut().toString() and w.act_save_card.shortcut().toString() == "Ctrl+S" and w.act_save_card.text() == "Enregistrer la carte"
tb = w.findChild(QToolBar)
textes = [a.text() for a in tb.actions() if a.text()]
assert textes.count("Enregistrer le projet") == 1 and not any("deck" in t.lower() for t in textes if "Enregistrer" in t), textes
fmenu = next(b for b in tb.findChildren(QToolButton) if b.text() == "Fichier").menu()
top = [a.text() for a in fmenu.actions() if not a.isSeparator()]
assert len(top) <= 9 and any(t.startswith('Enregistrer sous') for t in top) and any(t.startswith('Importer une carte') for t in top), top      # 9 : « Importer une carte / un deck » s'est ajouté (demande de l'utilisateur)
avance = next(a for a in fmenu.actions() if a.text() == "Avancé").menu()
av = [a.text() for a in avance.actions() if not a.isSeparator()]
assert len(av) == 9 and any("Profils d'impression" in t for t in av) and any("Dégradés et couleurs" in t for t in av) and any("Collections" in t for t in av) and any("propos" in t for t in av) and any("Types personnels" in t for t in av) and not any("V3" in t or "extensions" in t for t in av) and any("pack" in t.lower() for t in av), av
assert not any("V3" in t or "Changer de pack" in t for t in top)
dup = [a for a in w.actions() if a.text() == "Dupliquer la carte"]
assert dup and dup[0].shortcut().toString() == "Ctrl+D"
print("OK", top)
