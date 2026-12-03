"""Fenêtre « Collections » : liste, fiche (lecteurs, droits), entrées de l'utilisateur, création et réglages par l'auteur d'un pack installé, entrées du pack, refus de supprimer une collection lue ; pack livré en lecture seule."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace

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


from PySide6.QtWidgets import QDialog, QMessageBox
from yacm_app.dialogs import collections_dialog as cd
from yacm_app.dialogs.collection_auteur_dialog import CollectionAuteurDialog
from yacm_app.dialogs.collection_dialog import EntreeDialog

avertis = []
QMessageBox.warning = staticmethod(lambda *a, **k: avertis.append(a[2]))
QMessageBox.information = staticmethod(lambda *a, **k: None)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)

dlg = cd.CollectionsDialog(w)
noms = lambda: [dlg.liste.item(i).text() for i in range(dlg.liste.count())]
assert noms() == ["Symboles (2)"], noms()
assert "Lue par" in dlg.fiche.text() and "Symbole" in dlg.fiche.text() and "Vous pouvez" in dlg.fiche.text(), dlg.fiche.text()
assert dlg.boutons["nouvelle"].isVisibleTo(dlg) and dlg.boutons["reglages"].isVisibleTo(dlg) and not dlg.note.text()

# --- création et réglages (fenêtre de réglages simulée)
def valider(champs):
    def exec_(self):
        self.nom.setText(champs["nom"]); self.case_autre.setChecked(False)
        for d, v in champs.get("droits", {}).items(): self.droits[d].setChecked(v)
        self._valider()
        return QDialog.Accepted if self.valeurs else QDialog.Rejected
    return exec_
cd.ReglagesCollectionDialog.exec = valider({"nom": "Raretés", "droits": {"supprimer": False}})
dlg._nouvelle()
assert noms() == ["Raretés (0)", "Symboles (2)"] and dlg._cid() == "raretes", (noms(), dlg._cid())
c = pk.collection("raretes"); assert c["autre"] == "" and c["droits"]["supprimer"] is False and c["droits"]["ajouter"], c
cd.ReglagesCollectionDialog.exec = valider({"nom": "Raretés du jeu", "droits": {"ajouter": False}})
dlg._reglages()
assert pk.collection("raretes")["nom"] == "Raretés du jeu" and not pk.collection("raretes")["droits"]["ajouter"]
assert "Interdit par le pack" in dlg.fiche.text() and "ajouter" in dlg.fiche.text().split("Interdit")[1]

# --- entrées du pack
EntreeDialog.exec = lambda self: (self.libelle.setText("Commune"), QDialog.Accepted)[1]
auteur = CollectionAuteurDialog(pk, "raretes", dlg)
assert auteur.windowTitle().startswith("Entrées du pack") and not auteur.boutons["masquer"].isVisibleTo(auteur) and not auteur.boutons["exporter"].isVisibleTo(auteur)
auteur._ajouter()
assert [e["valeur"] for e in pk.collections_def["raretes"]["entrees"]] == ["commune"] and auteur.liste.count() == 1
auteur.liste.setCurrentRow(0)
assert auteur.boutons["modifier"].isEnabled() and auteur.boutons["supprimer"].isEnabled() and auteur.boutons["ajouter"].isEnabled()    # l'auteur n'a pas de droits à respecter
auteur._supprimer()
assert pk.collections_def["raretes"]["entrees"] == []

# --- suppression : refusée si un élément la lit, acceptée sinon
dlg._remplir("symboles"); dlg._supprimer()
assert avertis and "lue par" in avertis[-1] and "symboles" in pk.collections_def, avertis
dlg._remplir("raretes"); dlg._supprimer()
assert "raretes" not in pk.collections_def and noms() == ["Symboles (2)"]
assert dlg.modifiee()

# --- pack livré : lecture seule, ses collections se consultent
from yacm_engine import Pack
hors = tmp / "livre" / "cartes_classiques"; shutil.copytree(pack_dir, hors)
pl = Pack(hors, user=tmp / "DONNEES" / "cartes_classiques")
assert not cd.ca.modifiable(pl)
reel = w.data.pack
w.data.pack = pl
try:
    ro = cd.CollectionsDialog(w)
    assert not ro.boutons["nouvelle"].isVisibleTo(ro) and not ro.boutons["reglages"].isVisibleTo(ro) and not ro.boutons["supprimer"].isVisibleTo(ro)
    assert ro.boutons["entrees"].isEnabled() and "lecture seule" in ro.note.text() and ro.liste.count() == 1
finally:
    w.data.pack = reel
print("OK")
