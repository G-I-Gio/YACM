"""Onglet Historique : versions de la carte, opérations du deck, annulation, limites."""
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
ws.create_project("Dos"); ws.open_project("dos")
w.action_new("dos_valeur_catacombes")
hp = w.history_panel
w.tabs.setCurrentIndex(3)

# enregistrements successifs : une version chacun, la plus récente marquée « actuelle »
assert w.action_save()
w.card["valeurs"]["titre.texte"] = "PREMIER"; w.commit(); assert w.action_save()
w.card["valeurs"]["titre.texte"] = "SECOND"; w.commit(); assert w.action_save()
assert hp.lst_card.count() >= 3 and "actuelle" in hp.lst_card.item(0).text() and not hp.b_restore.isEnabled()
hp.lst_card.setCurrentRow(1)
assert hp.b_restore.isEnabled()
hp.restore_card()
assert w.card["valeurs"]["titre.texte"] == "PREMIER" and not w.dirty
assert ws.load_card(w.path)["valeurs"]["titre.texte"] == "PREMIER"
assert "Restauration" in hp.lst_card.item(0).text() and hp.lst_card.count() >= 4           # rien d'effacé, retour possible
hp.lst_card.setCurrentRow(1); hp.restore_card()
assert w.card["valeurs"]["titre.texte"] == "SECOND"

# modifications non enregistrées : confirmation avant de les perdre
w.card["valeurs"]["titre.texte"] = "BROUILLON"; w.commit()
ask = []
QMessageBox.question = staticmethod(lambda *a, **k: (ask.append(1), QMessageBox.Cancel)[1])
hp.lst_card.setCurrentRow(1); hp.restore_card()
assert ask and w.card["valeurs"]["titre.texte"] == "BROUILLON" and w.dirty
w.dirty = False

# opération du deck : génération de série puis annulation depuis le panneau
m = w.card
lg = ws.serie_lignes_defaut("dos_valeur"); lg[0]["valeurs"]["valeur"] = "D11-D13"
ws.generate_series(m, lg, "Essai"); w.refresh_history(); w.refresh_gallery()
assert hp.lst_deck.count() == 1 and "(3 carte(s))" in hp.lst_deck.item(0).text(), hp.lst_deck.item(0).text()
assert "restaurées" in hp.lbl_detail.text() and hp.b_undo.isEnabled()
n = len(ws.card_files())
hp.undo_op()
assert len(ws.card_files()) == n - 3 and hp.lst_deck.count() == 2 and "Annulation" in hp.lst_deck.item(0).text()
hp.lst_deck.setCurrentRow(0); hp.undo_op()                                                   # l'annulation s'annule
assert len(ws.card_files()) == n

# verrouiller / déverrouiller / supprimer des versions
n0 = hp.lst_card.count()
assert not hp.b_del.isEnabled() or hp.lst_card.selectedItems()
hp.lst_card.setCurrentRow(2)
assert hp.b_lock.isEnabled() and not hp.b_unlock.isEnabled() and hp.b_del.isEnabled()
hp.toggle_lock(False)
assert hp.lst_card.item(2).text().startswith("🔒") and hp.b_unlock.isEnabled() and not hp.b_del.isEnabled()
hp.lst_card.setCurrentRow(0); assert not hp.b_del.isEnabled()                     # la version actuelle ne se supprime pas
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
hp.lst_card.setCurrentRow(1); hp.delete_versions()
assert hp.lst_card.count() == n0 - 1
hp.lst_card.setCurrentRow(1); hp.toggle_lock(True)                                  # déverrouille
assert not hp.lst_card.item(1).text().startswith("🔒")
hp.lst_deck.setCurrentRow(0); hp.toggle_op_lock(False)
assert hp.lst_deck.item(0).text().startswith("🔒") and not hp.b_odel.isEnabled() and hp.b_ounlock.isEnabled()
hp.toggle_op_lock(True); nd = hp.lst_deck.count(); hp.delete_ops()
assert hp.lst_deck.count() == nd - 1

# limites
hp.sp_versions.setValue(5); hp.sp_ops.setValue(7)
assert ws.journal.max_versions == 5 and ws.journal.max_ops == 7 and ws.config()["historique_versions"] == 5
w.dirty = False
print("OK")
