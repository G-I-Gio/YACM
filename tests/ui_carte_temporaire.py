"""Deck temporaire : « Enregistrer la carte » (Ctrl+S) range la carte sans rendre le deck permanent (la question n'est posée qu'une fois) ;
« Importer le projet dans mes projets » le rend permanent."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp()); ws = Workspace(user=tmp); ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()
projets = tmp / "PROJETS"
questions = []
def exec_(self):
    questions.append(self.windowTitle()); self._choix = next(b for b in self.buttons() if b.text() == "Rester en session temporaire"); 
QMessageBox.exec = exec_
QMessageBox.clickedButton = lambda self: self._choix
assert w.act_save_card.shortcut().toString() == "Ctrl+S" and w.act_save.text() == "Enregistrer le projet"

ws.start_new_deck_session("Temp"); w.refresh_gallery()
w.action_new("tresor_classique"); w.card["valeurs"]["titre.texte"] = "UNE"; w.commit(); w._update_title()
assert w.act_save.text() == "Importer le projet dans mes projets"
w.act_save_card.trigger()
assert ws.session and not list(projets.iterdir()) and len(ws.card_files()) == 1 and len(questions) == 1, (questions, ws.session)
w.action_new("tresor_classique"); w.card["valeurs"]["titre.texte"] = "DEUX"; w.commit()
w.act_save_card.trigger()
assert ws.session and not list(projets.iterdir()) and len(ws.card_files()) == 2 and len(questions) == 1, "la question n'est posée qu'une fois"
# import explicite : le deck devient permanent, avec ses deux cartes
w.act_save.trigger()
assert ws.session is None and len(list(projets.iterdir())) == 1 and len(ws.card_files()) == 2
w._update_title(); assert w.act_save.text() == "Enregistrer le projet"
print("OK carte temporaire")
