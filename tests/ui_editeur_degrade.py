"""Lot 4 de la bibliothèque de dégradés : le nouvel éditeur (liste des repères, couleur sur place, outils, annuler / rétablir, « Partir de… », fiche nom / groupe /
étiquettes, boutons qui disent ce qu'ils font, nom déjà pris)."""
import json, os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import dialogs, ui
from yacm_app.dialogs import degrade, nom_pris, palettes_dialog
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
garde = []
def ouvrir(**kw):
    pe = kw.pop("pe", None) or {"type": "degrade", "nom": "Test", "stops": [{"pos": 0.0, "couleur": "#ff0000"}, {"pos": 1.0, "couleur": "#0000ff"}]}
    d = dialogs.GradientDialog(ws, pe, **{"mode": "nouveau", **kw})
    garde.append(d)
    return d
def couleurs(d): return [s["couleur"] for s in sorted(d.stops, key=lambda s: s["pos"])]

# 1. liste des repères, synchronisée avec la barre
d = ouvrir()
assert d.liste.count() == 2 and "#ff0000" in d.liste.item(0).text() and "0.0 %" in d.liste.item(0).text() and "100.0 %" in d.liste.item(1).text()
d.liste.setCurrentRow(1)
assert d.bar.sel == 1 and d.sp_pos.value() == 100 and d.couleur.ed_hex.text() == "#0000ff"
assert not d.b_annuler.isEnabled() and not d.b_retablir.isEnabled() and not d.b_del.isEnabled(), "deux repères : on ne peut pas en retirer"

# 2. couleur sur place : code hexadécimal (court, majuscules), refus lisible, pastille, historique
d.couleur.ed_hex.setText("#0F0"); d.couleur._saisie()
assert d.stops[1]["couleur"] == "#00ff00" and d.couleur.ed_hex.text() == "#00ff00" and d.b_annuler.isEnabled() and "#00ff00" in d.liste.item(1).text()
for mauvais in ("#gggggg", "rouge", "'; DROP TABLE", "#12345678", "é" * 9):
    d.couleur.ed_hex.setText(mauvais); d.couleur._saisie()
    assert d.stops[1]["couleur"] == "#00ff00" and d.couleur.lab_erreur.text(), mauvais
d.couleur.ed_hex.setText(""); d.couleur._saisie()
assert d.couleur.lab_erreur.text() == "" and d.stops[1]["couleur"] == "#00ff00"
d.couleur._pastille("#123456")
assert d.stops[1]["couleur"] == "#123456"
d.annuler(); assert d.stops[1]["couleur"] == "#00ff00" and d.b_retablir.isEnabled()
d.annuler(); assert d.stops[1]["couleur"] == "#0000ff" and not d.b_annuler.isEnabled()
d.retablir(); d.retablir(); assert d.stops[1]["couleur"] == "#123456" and not d.b_retablir.isEnabled()
d.annuler(); d.couleur._pastille("#abcdef")
assert not d.b_retablir.isEnabled(), "une nouvelle modification efface le rétablissement"

# Entrée dans le champ du code valide la couleur, pas la fenêtre (elle reste ouverte, rien n'est enregistré)
d = ouvrir()
d.show(); d.liste.setCurrentRow(1); d.couleur.ed_hex.setFocus(); d.couleur.ed_hex.setText("#0a0b0c")
QTest.keyClick(d.couleur.ed_hex, Qt.Key_Return)
assert d.stops[1]["couleur"] == "#0a0b0c" and d.result() == 0 and not hasattr(d, "saved_id"), "la fenêtre est restée ouverte"
for champ in (d.ed_name, d.ed_groupe, d.ed_tags, d.sp_pos):
    QTest.keyClick(champ, Qt.Key_Return)
assert d.result() == 0 and not hasattr(d, "saved_id")
assert not any(b.autoDefault() or b.isDefault() for b in d.findChildren(degrade.QPushButton))
d = ouvrir()
d.liste.setCurrentRow(1)
d.couleur.ed_hex.setText("#0F0"); d.couleur._saisie()

# 3. position : le spin note l'état en fin de saisie ; la liste se range
d.sp_pos.setValue(30); d.sp_pos.editingFinished.emit()
assert d.stops[1]["pos"] == 0.3 and d.b_annuler.isEnabled() and "30.0 %" in d.liste.item(1).text()

# 4. outils
d.stops[:] = [{"pos": 0.0, "couleur": "#111111"}, {"pos": 0.2, "couleur": "#222222"}, {"pos": 1.0, "couleur": "#333333"}]; d._noter()
d._outil(degrade.ed.inverser)
assert couleurs(d) == ["#333333", "#222222", "#111111"]
d._outil(degrade.ed.repartir)
assert sorted(s["pos"] for s in d.stops) == [0, 0.5, 1]
d.bar.sel = 0
d._dupliquer_repere()
assert len(d.stops) == 4 and d.bar.sel == 3 and d.stops[3]["couleur"] == d.stops[0]["couleur"]
d._del(); assert len(d.stops) == 3
d._outil(degrade.ed.miroir)
assert len(d.stops) >= 5 and d.stops[0]["couleur"] in couleurs(d)[-1:]
n = len(d.stops)
d.annuler(); assert len(d.stops) == 3
d.retablir(); assert len(d.stops) == n

# 5. la barre : un clic ajoute un repère, noté dans l'historique au relâchement
d = ouvrir()
QTest.mouseClick(d.bar, Qt.LeftButton, Qt.NoModifier, QPoint(20, d.bar.height() // 2))
assert len(d.stops) == 3 and d.b_annuler.isEnabled()
d.annuler(); assert len(d.stops) == 2

# 6. « Partir de… » : les repères d'un dégradé de la bibliothèque, annulable
pack_id = next(i for i, e in ws.degrades.items() if e["_origine"] == "DATA")
class Faux:
    def __init__(self, *x, **k): pass
    def exec(self): return 1
    def choix(self): return pack_id
palettes_dialog.PalettesDialog = Faux
d._partir_de()
assert d.stops == ws.degrades[pack_id]["stops"] and d.stops is d.bar.stops and d.liste.count() == len(d.stops)
d.annuler(); assert len(d.stops) == 2 and d.stops[0]["couleur"] == "#ff0000"
class Faux2(Faux):
    def choix(self): return "inconnu"
palettes_dialog.PalettesDialog = Faux2
d._partir_de(); assert len(d.stops) == 2, "choix inconnu : rien ne change"

# 7. fiche : nom, groupe, étiquettes enregistrés avec le dégradé ; l'éditeur de la bibliothèque les montre et les met à jour
d = ouvrir()
d.ed_name.setText("Aurore"); d.ed_groupe.setText("  Ciels  "); d.ed_tags.setText("Chaud, rose,  CHAUD , ")
assert d.chk_save.isChecked() and d.b_ok.text() == "Enregistrer et appliquer"
d.accept()
did = d.saved_id
assert d.result() == 1 and ws.degrades[did]["groupe"] == "Ciels" and ws.degrades[did]["tags"] == ["Chaud", "rose"]
e = ouvrir(pe=ws.peinture_degrade(did), mode="bibliotheque", cible_id=did)
assert e.ed_groupe.text() == "Ciels" and e.ed_tags.text() == "Chaud, rose" and e.b_ok.text() == "Enregistrer" and not e.chk_save.isVisibleTo(e)
e.ed_tags.setText("rose, aube"); e.stops[0]["couleur"] = "#fedcba"
e.accept()
f = json.loads(Path(ws.degrades[did]["_chemin"]).read_text(encoding="utf-8"))
assert f["tags"] == ["rose", "aube"] and f["groupe"] == "Ciels" and f["stops"][0]["couleur"] == "#fedcba" and f["nom"] == "Aurore"
assert did in ws.chercher_degrades("aube") and did in ws.chercher_degrades("ciels")
# vider la fiche retire groupe et étiquettes
e = ouvrir(pe=ws.peinture_degrade(did), mode="bibliotheque", cible_id=did)
e.ed_groupe.setText(""); e.ed_tags.setText(""); e.accept()
assert "groupe" not in ws.degrades[did] and "tags" not in ws.degrades[did]

# 8. boutons : copie -> « Appliquer à la carte » ; case cochée -> « Enregistrer et appliquer »
c = ouvrir(pe=ws.peinture_degrade(pack_id), mode="copie", cible_id=pack_id)
assert c.b_ok.text() == "Appliquer à la carte" and not c.chk_save.isChecked()
c.chk_save.setChecked(True); assert c.b_ok.text() == "Enregistrer et appliquer"

# 9. nom déjà pris dans l'éditeur : « Remplacer » écrase, « Autre nom » laisse la fenêtre ouverte
reponses = []
class Boite:
    Question, AcceptRole, RejectRole = 4, 0, 2
    def __init__(self, *a, **k): self.b = []
    def addButton(self, t, r): x = object(); self.b.append(x); return x
    def setInformativeText(self, t): pass
    def exec(self): self.rep = reponses.pop(0)
    def clickedButton(self): return self.b[self.rep]
nom_pris.QMessageBox = Boite
d = ouvrir(); d.ed_name.setText("aurore"); reponses.append(1); d.accept()
assert d.result() == 0 and len([i for i, x in ws.degrades.items() if x["nom"] == "Aurore"]) == 1
d.ed_name.setText("aurore"); d.stops[0]["couleur"] = "#010203"; reponses.append(0); d.accept()
assert d.result() == 1 and d.saved_id == did and ws.degrades[did]["stops"][0]["couleur"] == "#010203"
print("OK ui_editeur_degrade")
