"""`afficher_erreur` : une fenêtre d'avertissement avec le texte de l'erreur, et une trace dans le journal."""
import logging, os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication.instance() or QApplication([])
from yacm_app.erreurs import afficher_erreur

vus, traces = [], []
QMessageBox.warning = staticmethod(lambda parent, titre, texte: vus.append((titre, texte)))
class H(logging.Handler):
    def emit(self, r): traces.append(r.getMessage())
logging.getLogger("yacm").addHandler(H())
afficher_erreur(None, "Import impossible", ValueError("fichier illisible"))
assert vus == [("Import impossible", "fichier illisible")], vus
assert traces == ["Import impossible : fichier illisible"], traces
print("OK ui_erreurs")
