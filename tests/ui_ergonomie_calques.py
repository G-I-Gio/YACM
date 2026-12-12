"""Ergonomie des calques : noms d'objets numérotés, renommage (clic droit), sélection multiple visible dans la liste, boutons d'alignement nommés."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog
app = QApplication([])
from yacm_app import ui
from yacm_app.noms_objets import nom_unique
from yacm_app.workspace import Workspace

assert nom_unique("A", []) == "A" and nom_unique("A", ["A"]) == "A 2" and nom_unique("A", ["A", "A 2"]) == "A 3" and nom_unique("A 2", ["A", "A 2"]) == "A 3"
assert nom_unique("Image", ["image"]) == "Image"                                    # la casse compte : deux noms différents

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("tresor_classique")
for _ in range(3):
    w.add_text_object()
noms = [o["nom"] for o in w.card["objets"]]
assert noms == ["Encart de texte", "Encart de texte 2", "Encart de texte 3"], noms
w.duplicate_selected()
assert w.card["objets"][-1]["nom"] == "Encart de texte 4", w.card["objets"][-1]["nom"]

# boutons d'alignement : pictogramme et nom court
assert all("\n" in b.text() for b in w.b_align.values()) and w.b_align["gauche"].text().endswith("Gauche")

# renommage : le nom choisi survit à une modification du texte
cible = w.card["objets"][1]
QInputDialog.getText = staticmethod(lambda *a, **k: ("Mon titre", True))
w._renommer_objet(cible["id"])
assert cible["nom"] == "Mon titre" and cible["nom_perso"]
w.select("obj:" + cible["id"])
w.o_text.edit.setPlainText("autre texte")
w._objtext_edited()
assert cible["nom"] == "Mon titre", cible["nom"]
assert any(w.layers.item(i).text().endswith("Mon titre") for i in range(w.layers.count()))

# sélection multiple : lignes teintées dans la liste, titre du panneau explicite
w.select("obj:" + w.card["objets"][0]["id"])
w.preview.basculer_multi("obj:" + w.card["objets"][2]["id"])
QTest.qWait(50)
teintes = [w.layers.item(i).data(Qt.UserRole) for i in range(w.layers.count()) if w.layers.item(i).text().startswith("◆")]
assert sorted(teintes) == sorted("obj:" + w.card["objets"][i]["id"] for i in (0, 2)), teintes          # l'élément principal aussi
assert "2" in w.lbl_sel.text() and "Encart de texte" in w.lbl_sel.text(), w.lbl_sel.text()
w.preview.basculer_multi("obj:" + w.card["objets"][2]["id"])                       # retrait : le titre revient au nom de l'élément
assert "Encart de texte" in w.lbl_sel.text() and "sélectionnés" not in w.lbl_sel.text()
assert not any(w.layers.item(i).text().startswith("◆") for i in range(w.layers.count()))
# second accès : menu « Aligner » de la barre au-dessus de l'aperçu
w.select("obj:" + w.card["objets"][0]["id"])
w._remplir_menu_aligner()
acts = [a for a in w.menu_aligner.actions() if not a.isSeparator()]
assert len(acts) == 9 and not acts[0].isEnabled() and "carte" in acts[0].text() and acts[1].isEnabled() and not acts[-1].isEnabled()   # référence, 6 alignements, 2 répartitions (grisées : un seul élément)
acts[1].trigger()                                                                          # « Gauche »
cx, cy, ww, hh, rot = w.geom_of("obj:" + w.card["objets"][0]["id"])
assert abs(cx - ww / 2) < 1, (cx, ww)
w.dirty = False
print("OK ui_ergonomie_calques")
