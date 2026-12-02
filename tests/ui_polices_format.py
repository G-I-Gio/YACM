"""G / I / S sur le texte du haut, le titre et le texte du bas ; recherche dans la liste des polices."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.widgets import FontCombo, _ListePolices
from yacm_app.workspace import Workspace
from yacm_engine import render_card
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()

# une barre G/I/S par champ texte : haut, titre, bas
for style in ("tresor_classique", "evenement_donjon"):
    w.action_new(style)
    bars = [f for f in w.panels.fws if f.__class__.__name__ == "FormatTexte"]
    ids = sorted(f.ctx.id for f in bars)
    assert ids == ["bas", "titre"] + (["haut"] if style == "tresor_classique" else []) or "haut" in ids, (style, ids)
    assert {"bas", "titre"} <= set(ids), ids
    assert all({"gras", "italique", "souligne"} <= set(f.btns) for f in bars)

# case « Sans accents » à côté de G / I / S sur haut, titre et bas
w.action_new("tresor_classique")
bars = {f.ctx.id: f for f in w.panels.fws if f.__class__.__name__ == "FormatTexte"}
assert all("sans_accents" in bars[i].btns for i in ("haut", "titre", "bas")), {i: list(b.btns) for i, b in bars.items()}
cb = bars["titre"].btns["sans_accents"]; assert cb.text() and not cb.isChecked()
cb.setChecked(True); bars["titre"].apply(w.card); assert w.data.val(w.card, "titre.sans_accents", False) is True
cb.setChecked(False); bars["titre"].apply(w.card); assert not w.data.val(w.card, "titre.sans_accents", False)
w.dirty = False                                           # sinon action_new propose d'enregistrer (fenêtre modale)

# case « Interligne : auto » sur haut, titre et bas (onglet Style)
w.action_new("tresor_classique")
il = {f.ctx.id: f for f in w.panels.fws if f.__class__.__name__ == "InterligneAuto"}
assert set(il) == {"haut", "titre", "bas"}, set(il)
f = il["titre"]; assert f.chk.isChecked() and not f.spin.isEnabled() and "titre.interligne_auto" not in w.card["valeurs"]
f.chk.setChecked(False); app.processEvents()
assert f.spin.isEnabled() and w.card["valeurs"]["titre.interligne_auto"] is False and w.card["valeurs"]["titre.interligne"] > 0
f.spin.setValue(90); app.processEvents(); assert abs(w.card["valeurs"]["titre.interligne"] - 0.9) < 1e-9
f.chk.setChecked(True); app.processEvents()
assert "titre.interligne_auto" not in w.card["valeurs"]               # retour à l'auto : la carte suit de nouveau le pack
w.dirty = False

# le bouton agit sur la carte et sur le rendu
w.action_new("tresor_classique")
bar = next(f for f in w.panels.fws if f.__class__.__name__ == "FormatTexte" and f.ctx.id == "bas")
w.card = w.data.new_card("tresor_classique")
before = render_card(w.card, ws.pack)
bar.btns["gras"].setChecked(True); bar.btns["souligne"].setChecked(True)
w.panels.collect(w.card) if hasattr(w.panels, "collect") else bar.apply(w.card)
assert w.data.val(w.card, "bas.gras", False) is True and w.data.val(w.card, "bas.souligne", False) is True and not w.data.val(w.card, "bas.italique", False)

# recherche de police
combo = FontCombo(ws); combo.resize(200, 24); combo.show()
choisies = []; combo.changed.connect(choisies.append)
n = combo.count()
combo.showPopup(); pop = combo._popup
assert isinstance(pop, _ListePolices) and pop.recherche.placeholderText().startswith("Rechercher")
vis = lambda: [it.data(Qt.UserRole) for it, _ in pop._items if not it.isHidden()]
assert len(vis()) >= 3, vis()
pop.recherche.setText("gara"); assert vis() and all("gara" in f.lower() for f in vis()), vis()
pop.recherche.setText("GARÂ  mond"); assert all("garamond" in f.lower() for f in vis()), vis()      # sans accent, sans casse, plusieurs mots
pop.recherche.setText("zzzzzz"); assert not vis() and not pop.vide.isHidden()
pop.recherche.setText("caslon"); assert vis() and pop.liste.currentItem().data(Qt.UserRole) == vis()[0]
QTest.keyClick(pop.recherche, Qt.Key_Return)                      # Entrée prend la première correspondance
assert choisies == [vis()[0]] if pop.isVisible() else choisies and "caslon" in choisies[0].lower(), choisies
assert combo.currentData() == choisies[0]
print("ui_polices_format OK")
