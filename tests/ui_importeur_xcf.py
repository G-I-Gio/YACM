"""Importeur XCF dans l'application : menu Extensions (exempté, sans activation), création d'un deck, import, annulation, interrupteur général."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).parent))
from PySide6.QtWidgets import QApplication, QDialog, QInputDialog
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
from xcf_fabrique import Calque, fabriquer, markup

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
UID = "warhammer_quest:importeur_xcf"
f = tmp / "herse.xcf"
f.write_bytes(fabriquer(788, 1172, [
    Calque("MODIFIABLE", groupe=True, w=788, h=1172),
    Calque("TITRE", 118, 15, 300, 80, markup=markup("HERSE"), chemin=(0, 0)),
    Calque("REGLES", 19, 118, 750, 500, markup=markup("Une herse\ns'abat.", gras=True), chemin=(0, 1)),
    Calque("Tirez immédiatement une carte ...", 42, 1021, 700, 47, visible=False, markup=markup("Tirez immédiatement une carte Évènement"), chemin=(0, 2)),
    Calque("BASE NON MODIFIABLE", groupe=True, w=788, h=1172)]))

def entrees(menu):
    return [(a.text(), a.isEnabled(), a.menu()) for a in menu.actions() if not a.isSeparator()]

# --- 1. interrupteur coupé : rien n'est proposé
w.refresh_extensions_menu()
assert entrees(w.ext_menu)[0][0] == "Les extensions sont désactivées"
# --- 2. interrupteur activé : l'importeur est exempté (pas de « à autoriser »), son action est listée
ws.extensions.set_actif(True)
w.refresh_extensions_menu()
assert entrees(w.ext_menu)[0][0].startswith("Importeur XCF  (désactivée")          # interrupteur général seul : l'importeur reste décoché
ws.extensions.set_activee(ws.extensions.get(UID), True)
w.refresh_extensions_menu()
e = entrees(w.ext_menu)
assert e[0][0] == "Importeur XCF" and e[0][2] is not None, e
assert [a.text() for a in e[0][2].actions()] == ["Importer des cartes GIMP (XCF)…"]
assert ws.extensions.etat(ws.extensions.get(UID)) == "exemptee"
# --- 3. sans deck ouvert : il propose d'en créer un, ouvre la fenêtre, importe
QInputDialog.getText = staticmethod(lambda *a, **k: ("Mon import", True))
vus = []
def exec_factice(self):
    vus.append(type(self).__name__)
    if type(self).__name__ == "FenetreImport":
        self.ajouter([f])
        assert self.b_import.isEnabled() and self.entrees[0]["extrait"].titre == "HERSE"
        self.importer()
        return QDialog.Accepted
    return QDialog.Rejected
QDialog.exec = exec_factice
assert ws.project is None
w.action_extension(UID, "importer")
assert vus == ["FenetreImport"] and ws.project is not None
cartes = ws.card_files()
assert [p.name for p in cartes] == ["herse.yacmcard"]
c = ws.load_card(cartes[0])
assert c["valeurs"]["titre.texte"] == "HERSE" and c["valeurs"]["flux.regles"] == "Une herse s'abat."
assert "importée" in w.status.text(), w.status.text()
# --- 4. annulable depuis l'historique du deck
op = next(o for o in ws.journal.ops if "Import XCF" in o["label"])
ws.undo_op(op["id"], force=True)
assert ws.card_files() == []
# --- 4b. fenêtre : cartes à vérifier / déjà importées décochées, choix de l'utilisateur gardé, dossier récursif, option « une carte par numéro »
sous = tmp / "lot" / "sous" / "dossier"
sous.mkdir(parents=True)
(tmp / "lot" / "herse.xcf").write_bytes(f.read_bytes())
(sous / "12-65.XCF").write_bytes(f.read_bytes().replace(b"HERSE", b"HERSE"))                  # extension en majuscules, sous-dossier
(sous / "sans_titre.xcf").write_bytes(fabriquer(788, 1172, [
    Calque("MODIFIABLE", groupe=True, w=788, h=1172),
    Calque("REGLES", 19, 118, 750, 500, markup=markup("Règles sans titre."), chemin=(0, 0)),
    Calque("Tirez immédiatement une carte ...", 42, 1021, 700, 47, visible=False, markup=markup("Tirez immédiatement une carte Évènement"), chemin=(0, 1)),
    Calque("BASE NON MODIFIABLE", groupe=True, w=788, h=1172)]))
ws.extensions.set_actif(True)
dossier_choisi = {"d": str(tmp / "lot")}
from PySide6.QtWidgets import QFileDialog
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: dossier_choisi["d"])
def exec2(self):
    if type(self).__name__ != "FenetreImport":
        return QDialog.Rejected
    self.ajouter_dossier()
    noms = [e["chemin"].name for e in self.entrees]
    assert noms == ["12-65.XCF", "sans_titre.xcf", "herse.xcf"] or sorted(noms) == sorted(["12-65.XCF", "sans_titre.xcf", "herse.xcf"]), noms
    par = {e["chemin"].name: (r, e) for r, e in enumerate(self.entrees)}
    assert par["sans_titre.xcf"][1]["extrait"].critiques and not par["sans_titre.xcf"][1]["coche"]            # à vérifier : décochée
    assert "À VÉRIFIER" in self.table.item(par["sans_titre.xcf"][0], 5).text()
    assert par["herse.xcf"][1]["coche"] and par["12-65.XCF"][1]["extrait"].numeros == ["12", "65"]
    assert len(self.selection_a_importer()) == 2
    self.table.item(par["sans_titre.xcf"][0], 0).setCheckState(Qt.Checked)                              # l'utilisateur la coche : choix gardé après rafraîchissement
    self._remplir()
    assert len(self.selection_a_importer()) == 3
    self.table.item(par["sans_titre.xcf"][0], 0).setCheckState(Qt.Unchecked)
    self.cb_numeros.setChecked(True)
    self.importer()
    return QDialog.Accepted
from PySide6.QtCore import Qt
ws.extensions.set_activee(ws.extensions.get(UID), True)
QDialog.exec = exec2
w.action_extension(UID, "importer")
noms = sorted(p.stem for p in ws.card_files())
assert noms[-3:] == ["herse", "herse_12", "herse_65"] or {"herse_12", "herse_65"} <= set(noms), noms             # une carte par numéro du nom de fichier
# réimport : le même fichier est repéré (décoché, « DÉJÀ IMPORTÉ »)
def exec3(self):
    if type(self).__name__ != "FenetreImport":
        return QDialog.Rejected
    self.ajouter([tmp / "lot" / "herse.xcf"])
    e = self.entrees[0]
    assert e["deja"] and not e["coche"] and "DÉJÀ IMPORTÉ" in self.table.item(0, 5).text(), (e["deja"], e["coche"])
    assert not self.selection_a_importer()
    return QDialog.Rejected
QDialog.exec = exec3
w.action_extension(UID, "importer")
for p in ws.card_files():
    p.unlink()
QDialog.exec = exec_factice
# --- 5. interrupteur coupé après coup : l'action ne s'exécute plus
ws.extensions.set_actif(False)
vus.clear(); w.action_extension(UID, "importer")
assert vus == [] and ws.card_files() == []
print("ok ui importeur xcf")
os._exit(0)
