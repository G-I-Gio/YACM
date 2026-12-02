"""« Appliquer à d'autres cartes » compare à la carte telle qu'à l'ouverture : un enregistrement ne fait pas oublier les modifications."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.appliquer_dialog import ApplyToCardsDialog
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
ws.create_project("Deck"); ws.open_project("deck")
for n in "ab":
    c = ws.new_card("tresor_classique"); c["valeurs"]["titre.texte"] = n.upper(); ws.save_card(c, ws.project / f"{n}.yacmcard")
w.open_path(ws.project / "a.yacmcard")

w.card["valeurs"]["titre.peinture"] = {"type": "couleur", "couleur": "#12ab34"}
w.commit()
assert w.action_save()                                                        # enregistrée : le fichier est identique à la carte courante
dlg = ApplyToCardsDialog(w, "deck")
assert set(dlg._checked_keys()) == {"valeurs:titre.peinture"}, dlg._checked_keys()   # toujours détecté, comme avant l'enregistrement
dlg.close()

w.card["valeurs"]["titre.peinture"] = {"type": "couleur", "couleur": "#ff0000"}      # nouvelle modification puis ré-enregistrement
w.commit(); assert w.action_save()
assert set(ApplyToCardsDialog(w, "deck")._checked_keys()) == {"valeurs:titre.peinture"}

w.open_path(ws.project / "a.yacmcard")                                         # réouverture : la référence repart de l'état enregistré
assert not ApplyToCardsDialog(w, "deck")._checked_keys()
print("OK appliquer : comparé à l'ouverture")
