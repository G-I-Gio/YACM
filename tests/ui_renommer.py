"""Renommer une carte depuis la galerie (clic droit) : libellé, place conservée, éditeur rechargé, copie, export PNG nommé POS_NOM_ID."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
app = QApplication([])
from yacm_app import ui
from yacm_app.dialogs import ExportDialog
from yacm_app.workspace import Workspace
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()
QMessageBox.warning = staticmethod(lambda *a, **k: print("ATTENTION", a[2]))
QMessageBox.exec = lambda self: 0

p = ws.create_project("R"); ws.open_project(p.name)
for k, t in enumerate(["Alpha", "Beta", "Gamma"], 1):
    c = ws.new_card("evenement_donjon"); ws.set_card_title(c, t); ws.save_card(c, p / f"c{k}.yacmcard")
w.refresh_gallery()
lib = lambda: [w.gallery.item(i).text() for i in range(w.gallery.count())]
assert lib() == ["1. Alpha", "2. Beta", "3. Gamma"], lib()
f2 = p / "c2.yacmcard"

# renommage d'une carte non ouverte
QInputDialog.getText = staticmethod(lambda *a, **k: ("Boss final", True))
w._renommer_carte(f2, "Beta")
assert lib() == ["1. Alpha", "2. Boss final", "3. Gamma"], lib()
assert [f.name for f in ws.card_files()] == ["c1.yacmcard", "c2.yacmcard", "c3.yacmcard"]
w.search.setText("boss"); w._filter_gallery("boss")
assert [w.gallery.item(i).isHidden() for i in range(3)] == [True, False, True]
w.search.setText("")

# annuler le dialogue ne change rien ; carte ouverte : l'éditeur est rechargé avec le nouveau nom
QInputDialog.getText = staticmethod(lambda *a, **k: ("Nope", False))
w._renommer_carte(f2, "Boss final"); assert lib()[1] == "2. Boss final"
w.open_path(f2)
QInputDialog.getText = staticmethod(lambda *a, **k: ("Ogre", True))
w._renommer_carte(f2, "Boss final")
assert w.card.get("nom") == "Ogre" and not w.dirty and lib()[1] == "2. Ogre"
w.action_save(); assert ws.load_card(f2)["nom"] == "Ogre"        # l'enregistrement de l'éditeur ne perd pas le nom

# copie : nouvel identifiant, nom suffixé
w.action_duplicate()
fs = ws.card_files(); assert len(fs) == 4
cp = ws.load_card(fs[-1]); assert cp["nom"] == "Ogre (copie)" and cp["id"] != ws.load_card(f2)["id"]

# export PNG individuels : POS_NOM_ID
d = ExportDialog(ws, ws.card_files(), ws.load_card(f2), f2.stem, w)
assert d.cb_nommage.currentData() == "pos_nom_id"
d.chk_card.setChecked(False); d.chk_sheet.setChecked(False); d.chk_all.setChecked(True)
d.ed_dir.setText(str(tmp / "out")); d.custom = True
d.cb_scale.setCurrentIndex(0)
d._export()
got = sorted(x.name for x in (tmp / "out" / "cartes").glob("*.png"))
att = sorted(f"{i:02d}_{n}_{ws.load_card(f)['id']}.png" for i, (n, f) in enumerate(zip(["alpha", "ogre", "gamma", "ogre_copie"], ws.card_files()), 1))
assert got == att, (got, att)
d.cb_nommage.setCurrentIndex(d.cb_nommage.findData("nom"))
d._save_choices(); assert ws.deck()["export"]["nommage"] == "nom"
print("ui_renommer OK")
