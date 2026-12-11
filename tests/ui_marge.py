"""Section « Marge » de l'onglet Style : héritée ou propre à la carte, épaisseur, couleur automatique ou choisie, sauvegarde dans un style perso."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.interface import MargeCarte
from yacm_app.workspace import Workspace
from yacm_engine import render_card

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
for style in ("evenement_simple", "monstre_parchemin", "piece_couloir"):          # la section existe pour tous les types
    w.action_new(style); w.dirty = False
    assert sum(isinstance(f, MargeCarte) for f in w.panels.fws) == 1, style
w.action_new("evenement_simple"); w.dirty = False
m = next(f for f in w.panels.fws if isinstance(f, MargeCarte))
assert not m.chk.isChecked() and m.spin.value() == 10 and not m.spin.isEnabled() and "Héritée" in m.lbl.text()
assert "marge" not in w.card
m.chk.setChecked(True); app.processEvents()
assert w.card["marge"] == {"px": 10.0, "couleur": "auto"} and m.spin.isEnabled()
m.spin.setValue(25); app.processEvents()
assert w.card["marge"]["px"] == 25.0
assert abs(render_card(w.card, ws.pack, with_report=True)[1].marge[2] - (780 - 50) / 780) < 1e-6
m.couleur = "#ff0000"; m.cb.setCurrentIndex(1); app.processEvents()
assert w.card["marge"] == {"px": 25.0, "couleur": "#ff0000"} and render_card(w.card, ws.pack).pixelColor(2, 2).name() == "#ff0000"
# enregistrer comme style : la marge de la carte devient celle du style
from yacm_engine import styles as sty
obj = sty.save_style(ws.pack, w.card, "Test", "test_marge")
assert obj["marge"] == {"px": 25.0, "couleur": "#ff0000"}, obj.get("marge")
# décocher : retour à l'héritage
m.chk.setChecked(False); app.processEvents()
assert "marge" not in w.card and m.spin.value() == 10
# arrondi des coins : grisé sans marge propre, case + rayon, enregistré dans la carte, redressé si le style arrondit
assert not m.chk_r.isEnabled() and not m.spin_r.isEnabled()
m.chk.setChecked(True); app.processEvents()
assert m.chk_r.isEnabled() and not m.chk_r.isChecked() and not m.spin_r.isEnabled() and "rayon" not in w.card["marge"]
m.couleur = "#00ff00"; m.cb.setCurrentIndex(1); app.processEvents()
m.chk_r.setChecked(True); app.processEvents()
assert m.spin_r.isEnabled() and w.card["marge"]["rayon"] == float(m.spin_r.value()) == 24.0
m.spin_r.setValue(36); app.processEvents()
assert w.card["marge"]["rayon"] == 36.0 and render_card(w.card, ws.pack).pixelColor(10, 16).name() == "#00ff00" != render_card({**w.card, "marge": {"px": 10, "couleur": "#00ff00"}}, ws.pack).pixelColor(10, 16).name()
m.spin.setValue(0); app.processEvents()
assert not m.chk_r.isEnabled() and "rayon" not in w.card["marge"], "sans marge : pas d'arrondi"
m.spin.setValue(10); app.processEvents()
assert m.chk_r.isEnabled() and w.card["marge"]["rayon"] == 36.0
m.chk_r.setChecked(False); app.processEvents()
assert "rayon" not in w.card["marge"]
m.chk.setChecked(False); app.processEvents()
assert "marge" not in w.card and not m.chk_r.isEnabled()
ws.pack.manifest["defauts"]["marge"] = {"px": 10, "couleur": "auto", "rayon": 20}       # le pack arrondit : section héritée affichée, redressable par la carte
m.load(w.card)
assert m.chk_r.isChecked() and m.spin_r.value() == 20 and not m.chk_r.isEnabled() and "20" in m.lbl.text()
m.chk.setChecked(True); app.processEvents()
m.chk_r.setChecked(False); app.processEvents()
assert w.card["marge"]["rayon"] == 0.0
ws.pack.manifest["defauts"]["marge"] = {"px": 10, "couleur": "auto"}
m.chk.setChecked(False); app.processEvents()
# recharger une carte : l'état de la section suit la carte
w.card["marge"] = {"px": 7}
m.load(w.card)
assert m.chk.isChecked() and m.spin.value() == 7 and m.cb.currentData() == "auto"
# la couleur de la marge se choisit comme les autres couleurs : menu des couleurs du pack, favoris, récentes (pas le sélecteur système)
import yacm_app.widgets_peinture as wp, yacm_app.fenetre.objets as objets
appels = []
wp.choisir_couleur = lambda data, ancre, depart, titre="", alpha=False: (appels.append((ancre, titre, alpha)), "#336699")[1]
m.chk.setChecked(True); m.cb.setCurrentIndex(1); app.processEvents()
m.btn.click(); app.processEvents()
assert appels == [(m.btn, "Couleur de la marge", False)] and w.card["marge"]["couleur"] == "#336699" and m.cb.currentData() == "choisie"
# idem pour le cadre et le fond d'un encart de texte (la transparence n'est proposée que pour le fond)
objets.choisir_couleur = lambda data, ancre, depart, titre="", alpha=False: (appels.append((ancre, titre, alpha)), "#80ff0000" if alpha else "#112233")[1]
w.add_text_object(); app.processEvents()
w._cadre_color("couleur"); w._cadre_color("fond"); app.processEvents()
o = w.sel_obj()
assert o["cadre"]["couleur"] == "#112233" and o["cadre"]["fond"] == "#80ff0000", o["cadre"]
assert appels[-2][2] is False and appels[-1][2] is True and appels[-2][0] is w.o_cadre_col and appels[-1][0] is w.o_fond_col
print("OK")
