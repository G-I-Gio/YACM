"""Collections dans la fenêtre : la liste déroulante d'une carte (bouton « … », entrée masquée gardée), la fenêtre de la collection (boutons selon les droits et la sélection)."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QToolButton
app = QApplication.instance() or QApplication([])
from PySide6.QtCore import Qt
from yacm_app import ui
from yacm_app.choix_collection import _rafraichir, valeurs_utilisees
from yacm_app.dialogs.collection_dialog import CollectionDialog
from yacm_app.interface import Choix
from yacm_app.workspace import Workspace
from yacm_engine import collections_edition as ce

tmp = Path(tempfile.mkdtemp())
pack_dir = tmp / "PACKS" / "cartes_classiques"
shutil.copytree(ROOT / "exemples" / "cartes_classiques", pack_dir)
(pack_dir / "collections").mkdir()
(pack_dir / "collections" / "symboles.json").write_text(json.dumps({"nom": "Symboles", "autre": "Autre…", "entrees": [
    {"valeur": "r", "libelle": "Rouge", "image": "coeur_grand.png"}, {"valeur": "v", "libelle": "Vert", "image": "pique_grand.png"}]}), encoding="utf-8")
t = json.loads((pack_dir / "types" / "carte_jeu.json").read_text(encoding="utf-8"))
t["graphe"]["sym"] = {"noeud": "image_choix", "nom": "Symbole", "entrees": {"options": "$collections.symboles", "zone": [0, 0, 100, 100]}, "ui": {"section": "Carte", "ordre": 9}}
t["pile"] = list(t.get("pile") or t["graphe"].keys()) + ["sym"]
(pack_dir / "types" / "carte_jeu.json").write_text(json.dumps(t), encoding="utf-8")

ws = Workspace(user=tmp)
ws.open_pack("cartes_classiques")
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()
ws.create_project("Test"); ws.open_project("test")
w.action_new(next(sid for sid, st in ws.styles.items() if st.get("type") == "carte_jeu" or True))
app.processEvents()
assert w.card.get("type") == "carte_jeu", w.card.get("type")
pk = ws.pack
assert not [e for e in pk.errors if "ollection" in e], pk.errors

def choix_sym():
    return next(f for f in w.panels.fws if isinstance(f, Choix) and f.ctx.id == "sym")

# --- liste déroulante de la carte
f = choix_sym()
assert [f.combo.itemData(i) for i in range(f.combo.count())] == ["r", "v", "autre"]
assert [b.text() for b in f.widget.findChildren(QToolButton)] == ["…"], "bouton de gestion de la collection"
v = ce.ajouter(pk, "symboles", "Étoile", image=str(pack_dir / "images" / "trefle_grand.png"))
_rafraichir(w); app.processEvents()
f = choix_sym()
assert [f.combo.itemData(i) for i in range(f.combo.count())] == ["r", "v", v, "autre"], "l'entrée ajoutée apparaît, sans rouvrir le pack"

# --- entrée masquée : plus proposée, mais gardée sur la carte qui l'utilise
w.card.setdefault("valeurs", {})["sym.choix"] = "v"; w.sync_ui()
ce.masquer(pk, "symboles", "v"); _rafraichir(w); app.processEvents()
f = choix_sym()
assert f.combo.currentData() == "v" and "(masquée)" in f.combo.currentText(), (f.combo.currentData(), f.combo.currentText())
assert f.combo.findData("r") >= 0
w.card["valeurs"]["sym.choix"] = "r"; w.sync_ui()
f = choix_sym()
assert f.combo.findData("v") < 0, "la carte suivante n'a pas l'entrée masquée de la précédente"
w.card["valeurs"]["sym.choix"] = "v"; w.sync_ui()
assert "v" in valeurs_utilisees(ws, w.card)
try: ce.supprimer(pk, "symboles", v, utilisees={v}); raise SystemExit("suppression d'une entrée utilisée : refus attendu")
except ValueError: pass

# --- fenêtre de la collection
dlg = CollectionDialog(pk, "symboles", w, utilisees=lambda: valeurs_utilisees(ws, w.card))
noms = lambda: [dlg.liste.item(i).text() for i in range(dlg.liste.count())]
assert len(noms()) == 3 and "(masquée)" in noms()[1] and "(ajoutée)" in noms()[2], noms()
def selection(valeur):
    for i in range(dlg.liste.count()):
        if dlg.liste.item(i).data(Qt.UserRole) == valeur: dlg.liste.setCurrentRow(i)
def actifs(): return {k for k, b in dlg.boutons.items() if b.isEnabled() and k not in ("exporter", "importer")}
selection("r")
assert actifs() == {"ajouter", "modifier", "dupliquer", "monter", "descendre", "masquer"}, actifs()      # entrée du pack intacte : ni restaurer ni supprimer
selection("v")
assert "restaurer" in actifs() and dlg.boutons["masquer"].text() == "Afficher", actifs()
selection(v)
assert "supprimer" in actifs() and "restaurer" not in actifs(), actifs()
dlg.filtre.setText("étoile")
assert len(noms()) == 1 and not {"monter", "descendre"} & actifs(), (noms(), actifs())                     # pas de déplacement dans une liste filtrée
dlg.filtre.setText("")
dlg._deplacer(-1)
assert [o["valeur"] for o in pk.collection("symboles")["entrees"]][:3] == ["r", v, "v"]
assert dlg.modifiee()
assert dlg.windowTitle().startswith("Collection") and "Symboles" in dlg.windowTitle()
# --- droits en clair, bouton grisé avec sa raison, export / import
assert "Vous pouvez" in dlg.droits.text() and "Interdit" not in dlg.droits.text(), dlg.droits.text()
assert "exporter" in dlg.boutons and "importer" in dlg.boutons
sortie = tmp / "partage" / "s.yacmlib"
from PySide6.QtWidgets import QFileDialog, QMessageBox
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(sortie), ""))
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(sortie), ""))
infos = []
QMessageBox.information = staticmethod(lambda *a, **k: infos.append(a[2]))
dlg._exporter(); assert sortie.is_file() and infos, infos
dlg._importer(); assert "ignorée" in infos[-1] and "0 entrée(s) ajoutée(s)" in infos[-1], infos

pk.collection("symboles")["droits"].update(ajouter=False, supprimer=False)                    # le pack retire des droits : la fenêtre le dit et le dit sur le bouton
dlg2 = CollectionDialog(pk, "symboles", w)
assert "Interdit par le pack" in dlg2.droits.text() and "ajouter" in dlg2.droits.text().split("Interdit")[1], dlg2.droits.text()
assert not dlg2.boutons["ajouter"].isEnabled() and dlg2.boutons["ajouter"].toolTip() == "Non autorisé par le pack."
pk.collection("symboles")["droits"].update(ajouter=True, supprimer=True)

# --- entrée « du fichier » : elle ne se modifie pas, mais se duplique
pk.collection("symboles")["entrees"].append({"valeur": "f", "libelle": "Figée", "origine": "fichier", "modifie": False, "masque": False})
dlg3 = CollectionDialog(pk, "symboles", w)
for i in range(dlg3.liste.count()):
    if dlg3.liste.item(i).data(Qt.UserRole) == "f": dlg3.liste.setCurrentRow(i)
on = {k for k, b in dlg3.boutons.items() if b.isEnabled()}
assert "(du fichier)" in dlg3.liste.currentItem().text() and {"dupliquer", "masquer"} <= on and not {"modifier", "supprimer", "monter", "descendre"} & on, on
assert "adopter" in on
assert "importez" in dlg3.boutons["modifier"].toolTip()
selection_r = [i for i in range(dlg3.liste.count()) if dlg3.liste.item(i).data(Qt.UserRole) == "r"][0]
dlg3.liste.setCurrentRow(selection_r)
assert not dlg3.boutons["adopter"].isEnabled(), "une entrée du pack ne s'importe pas"
pk.collection("symboles")["entrees"].pop()

# --- ⚙ : la carte n'offre pas le bouton « … » quand l'élément ne l'autorise pas, ni quand le pack n'autorise rien
def boutons_carte(): return [b.text() for b in choix_sym().widget.findChildren(QToolButton)]
assert boutons_carte() == ["…"]
ui_sym = pk.types["carte_jeu"]["graphe"]["sym"]["ui"]
ui_sym["gestion_collection"] = False; pk.collections_version += 1                               # (le réglage lui-même est testé dans test_collections_types)
w.sync_ui(); app.processEvents()
assert boutons_carte() == [], boutons_carte()
del ui_sym["gestion_collection"]; pk.collections_version += 1
w.sync_ui(); app.processEvents()
assert boutons_carte() == ["…"]
print("OK")
