"""« Enregistrer le deck » : importe un deck temporaire (sans seconde question), enregistre la carte modifiée au passage."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
projets = tmp / "PROJETS"
assert w.act_save.text() == "Enregistrer le projet" and w.b_apply.menu() is not None
QMessageBox.exec = lambda self: (_ for _ in ()).throw(AssertionError("question inattendue"))
ws.start_new_deck_session("Mon deck"); w.refresh_gallery()
w.action_new("tresor_classique")
w.card["valeurs"]["titre.texte"] = "NOUVELLE"; w.commit()
assert w.dirty and ws.session and not list(projets.iterdir())
w.action_save_deck()
assert ws.session is None and len(list(projets.iterdir())) == 1 and not w.dirty
assert any(f.exists() for f in ws.card_files()) and ws.load_card(ws.card_files()[0])["valeurs"]["titre.texte"] == "NOUVELLE"
# deck déjà dans les projets : enregistre la carte modifiée, confirme
w.card["valeurs"]["titre.texte"] = "MODIFIEE"; w.commit()
w.action_save_deck()
assert not w.dirty and ws.load_card(w.path)["valeurs"]["titre.texte"] == "MODIFIEE" and "enregistré" in w.status.text()
w.dirty = False
print("OK")

# une carte neuve, même sans aucune modification, entre dans le deck avec « Enregistrer le projet »
w.action_new("tresor_classique"); assert not w.dirty and w.path is None
n0 = len(ws.card_files())
w.action_save_deck()
assert len(ws.card_files()) == n0 + 1 and w.path is not None and w.path.exists() and not w.dirty, "carte neuve non enregistrée"
w.action_save_deck(); assert len(ws.card_files()) == n0 + 1, "un second enregistrement ne crée pas de doublon"
print("OK carte neuve")
# deck temporaire + carte neuve intacte : le deck est importé avec la carte
ws.close_project(); ws.start_new_deck_session("Temporaire"); w.refresh_gallery()
w.action_new("tresor_classique"); assert not w.dirty and ws.session
w.action_save_deck()
assert ws.session is None and len(ws.card_files()) == 1, "deck temporaire : carte neuve perdue"
print("OK deck temporaire")
