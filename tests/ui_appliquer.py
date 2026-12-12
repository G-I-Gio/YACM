"""Bouton « Appliquer à d'autres cartes » : fenêtre des réglages et des cartes, application, protection, Annuler dans la barre d'état."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialogButtonBox
app = QApplication([])
from yacm_app import ui
from yacm_app.appliquer_dialog import ApplyToCardsDialog
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
assert w.apply_box.isHidden()                                                  # sans deck ouvert : rien à appliquer
ws.create_project("Deck"); ws.open_project("deck"); w.refresh_gallery()
assert not w.apply_box.isHidden()
for n, st in (("a", "tresor_classique"), ("b", "tresor_classique"), ("c", "tresor_classique"), ("e", "equipement_base")):
    c = ws.new_card(st); c["valeurs"]["titre.texte"] = n.upper(); ws.save_card(c, ws.project / f"{n}.yacmcard")
w.open_path(ws.project / "a.yacmcard")
w.refresh_gallery()
assert not w.act_apply_serie.isEnabled()

# modifications non enregistrées sur la carte ouverte
grad = {"type": "couleur", "couleur": "#12ab34"}
w.card["valeurs"]["titre.peinture"] = grad
w.card["valeurs"]["titre.texte"] = "TITRE A"
o = ws.make_text_object(w.card); o["id"] = "o1"; w.card["objets"] = [o]
w.commit()

dlg = ApplyToCardsDialog(w, "deck")
assert not dlg.r_serie.isVisibleTo(dlg) and dlg.r_deck.isChecked() and len(dlg.files) == 3
checked = set(dlg._checked_keys())
assert checked == {"valeurs:titre.peinture"}, checked                           # seule l'apparence modifiée est cochée d'office
labels = [dlg.tree.topLevelItem(i).text(0) for i in range(dlg.tree.topLevelItemCount())]
assert any("Textes" in x for x in labels) and any("Objets" in x for x in labels) and not any("Éléments" in x for x in labels)
n_before = sum(dlg.tree.topLevelItem(i).childCount() for i in range(dlg.tree.topLevelItemCount()))
dlg.chk_all.setChecked(True)                                                    # « Afficher tous les réglages »
n_all = sum(dlg.tree.topLevelItem(i).childCount() for i in range(dlg.tree.topLevelItemCount()))
assert n_all > n_before and dlg._checked_keys() == checked                      # la sélection survit à l'affichage
assert "3 carte(s) seront modifiées" in dlg.lbl.text().replace("<b>", "").replace("</b>", ""), dlg.lbl.text()
assert dlg.bb.button(QDialogButtonBox.Ok).isEnabled()
# colonne « Cartes » : champ présent sur 3 / 3
it = next(dlg.tree.topLevelItem(i).child(j) for i in range(dlg.tree.topLevelItemCount()) for j in range(dlg.tree.topLevelItem(i).childCount())
          if dlg.tree.topLevelItem(i).child(j).data(0, Qt.UserRole) == "valeurs:titre.peinture")
assert it.text(1) == "3 / 3"
# sélection de cartes + raccourcis
dlg.r_sel.setChecked(True)
assert dlg.targets() == [] and not dlg.bb.button(QDialogButtonBox.Ok).isEnabled()
dlg._pick(lambda c, f: c.get("type") == w.card["type"]); assert len(dlg.targets()) == 2 and dlg.r_sel.isChecked()
dlg._pick(lambda c, f: True); assert len(dlg.targets()) == 3
dlg.chk_replace.setChecked(True); assert not dlg.warn.isHidden(); dlg.chk_replace.setChecked(False)
# aucun réglage coché : on ne peut pas appliquer
dlg._check_all(False); assert not dlg.bb.button(QDialogButtonBox.Ok).isEnabled()
dlg._check_all(True)
# objets et textes décochés d'office : cocher les objets seulement
dlg._check_all(False)
for i in range(dlg.tree.topLevelItemCount()):
    g = dlg.tree.topLevelItem(i)
    for j in range(g.childCount()):
        if g.child(j).data(0, Qt.UserRole) == "valeurs:titre.peinture":
            g.child(j).setCheckState(0, Qt.Checked)
dlg.r_deck.setChecked(True)

# application via l'action (la fenêtre est pilotée sans être montrée)
ApplyToCardsDialog.exec = lambda self: 1
w.action_apply_cards("deck")
for n in "bce":
    c = ws.load_card(ws.project / f"{n}.yacmcard")
    assert c["valeurs"]["titre.peinture"] == grad and c["valeurs"]["titre.texte"] == n.upper() and not c["objets"], n
assert ws.load_card(ws.project / "a.yacmcard")["valeurs"]["titre.texte"] == "TITRE A" and not w.dirty      # la source est enregistrée
assert not w.b_status_undo.isHidden() and "3 carte" in w.b_status_undo.text()
assert w.history_panel and ws.journal.history_ops()[0]["kind"] == "appliquer"

# Annuler dans la barre d'état
w.action_undo_application()
for n in "bce":
    assert ws.load_card(ws.project / f"{n}.yacmcard")["valeurs"]["titre.peinture"] != grad
assert w.b_status_undo.isHidden() and ws.load_card(ws.project / "a.yacmcard")["valeurs"]["titre.texte"] == "A"
assert w.card["valeurs"]["titre.texte"] == "A"                                  # l'éditeur reflète la carte restaurée
w.dirty = False

# série : l'entrée « La série entière » apparaît et cible les cartes de la série seulement
ws.create_project("Serie"); ws.open_project("serie"); w.refresh_gallery()
m = ws.new_card("dos_valeur_catacombes")
lg = ws.serie_lignes_defaut("dos_valeur"); lg[0]["valeurs"]["valeur"] = "D11-D13"
ws.generate_series(m, lg, "S")
other = ws.new_card("tresor_classique"); ws.save_card(other, ws.project / "zz_autre.yacmcard")
w.open_path(next(f for f in ws.card_files() if f.stem == "d11")); w.refresh_gallery()
assert w.act_apply_serie.isEnabled()
d2 = ApplyToCardsDialog(w, "serie")
assert d2.r_serie.isVisibleTo(d2) and d2.r_serie.isChecked() and [f.stem for f in d2.targets()] == ["d12", "d13"]
d2.r_deck.setChecked(True); assert len(d2.targets()) == 3
assert not any(c["key"].endswith("valeur.texte") for c in d2.cands)              # les variables propres à chaque carte ne s'appliquent pas
w.dirty = False
# fermer le deck : le bouton « Annuler l'application » disparaît (il ne vaut que pour le deck où l'application a eu lieu)
w.b_status_undo.setVisible(True); w._last_app = (str(ws.project), "x")
w.action_close()
assert ws.project is None and w.b_status_undo.isHidden(), "bouton resté visible après fermeture du deck"
print("OK")
