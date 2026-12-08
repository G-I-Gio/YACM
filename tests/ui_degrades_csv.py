"""Import / export CSV de dégradés (NOM_DU_DEGRADE;VALEUR1;POSITION_DU_SLIDER_VALEUR_1;VALEUR2;POSITION_DU_SLIDER_VALEUR_2) : lecture, erreurs ligne par ligne,
écriture identique à l'exemple, import dans mes dégradés (doublons, noms pris, droit d'ajout), codage Windows, boutons de la fenêtre."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import dialogs, ui
from yacm_app.workspace import Workspace
from yacm_engine import degrades_csv

EXEMPLE = """NOM_DU_DEGRADE;VALEUR1;POSITION_DU_SLIDER_VALEUR_1;VALEUR2;POSITION_DU_SLIDER_VALEUR_2
Or vif;#ECF400;0.0;#C77A00;1.0
Émeraude vive;#C0F400;0.0;#087840;1.0
Rubis vif;#FF6040;0.0;#A00028;1.0
"""
# 1. lecture et réécriture identique à l'exemple
lus, erreurs = degrades_csv.lire(EXEMPLE)
assert not erreurs and [d["nom"] for d in lus] == ["Or vif", "Émeraude vive", "Rubis vif"]
assert lus[0]["stops"] == [{"pos": 0.0, "couleur": "#ecf400"}, {"pos": 1.0, "couleur": "#c77a00"}]
assert degrades_csv.ecrire(lus).replace("\r\n", "\n") == EXEMPLE, "écrit exactement comme l'exemple"
assert degrades_csv.lire(degrades_csv.ecrire(lus)) == (lus, []), "aller-retour sans perte"

# 2. variantes tolérées et erreurs signalées
lus, erreurs = degrades_csv.lire("﻿A;#ffffff;0,0;000000;1\n\nB;#aaaaaa;0;#bbbbbb;0.5;#cccccc;1\n")
assert [d["nom"] for d in lus] == ["A", "B"] and len(lus[1]["stops"]) == 3 and lus[0]["stops"][1]["couleur"] == "#000000" and not erreurs
lus, erreurs = degrades_csv.lire("X;#fff;0;#000000;1\nY;#aaaaaa;0.0;#bbbbbb;2\n;#aaaaaa;0;#bbbbbb;1\nZ;#aaaaaa;0\nOK;#aaaaaa;1;#bbbbbb;0\n")
assert [d["nom"] for d in lus] == ["OK"] and lus[0]["stops"][0]["pos"] == 0.0, "repères remis dans l'ordre"
assert len(erreurs) == 4 and erreurs[0].startswith("ligne 1") and erreurs[3].startswith("ligne 4"), erreurs

# 3. espace de travail : import dans mes dégradés
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
f = tmp / "d.csv"
f.write_text(EXEMPLE, encoding="utf-8-sig")
r = ws.importer_degrades_csv(f)
assert r == {"ajoutes": 3, "ignores": 0, "remplaces": 0, "erreurs": []}, r
# « Or vif » existe dans le pack (verrouillé) : l'import ne le remplace pas, il l'ajoute sous « Or vif (importé) »
assert sorted(e["nom"] for e in ws._mes_degrades()) == ["Or vif (importé)", "Rubis vif", "Émeraude vive"] and all(e["_origine"] == "USERDATA" for e in ws._mes_degrades())
assert ws.importer_degrades_csv(f) == {"ajoutes": 0, "ignores": 3, "remplaces": 0, "erreurs": []}, "deuxième import : rien de nouveau"
f.write_text("Or vif;#000000;0.0;#ffffff;1.0\nOr vif;#111111;0.0;#eeeeee;1.0\n", encoding="utf-8")
r = ws.importer_degrades_csv(f)
noms = sorted(e["nom"] for e in ws._mes_degrades() if e["nom"].startswith("Or vif"))
assert r["ajoutes"] == 2 and noms == ["Or vif (importé 2)", "Or vif (importé 3)", "Or vif (importé)"], noms
f.write_bytes("Émeraude;#00ff00;0.0;#003300;1.0\n".encode("cp1252"))
assert ws.importer_degrades_csv(f)["ajoutes"] == 1 and any(e["nom"] == "Émeraude" for e in ws._mes_degrades()), "codage Windows"

# 4. export : les miens, ou tous (pack compris)
g = tmp / "export.csv"
assert ws.exporter_degrades_csv(g) == len(ws._mes_degrades())
mien, _ = degrades_csv.lire(g.read_text(encoding="utf-8-sig"))
assert {d["nom"] for d in mien} == {e["nom"] for e in ws._mes_degrades()}
assert g.read_bytes().startswith(b"\xef\xbb\xbf"), "BOM : s'ouvre avec les accents dans un tableur"
assert ws.exporter_degrades_csv(g, ("DATA", "USERDATA")) == len(ws.degrades) - len([e for e in ws.degrades.values() if e["_origine"] == "FICHIER"])
assert "Vert" in g.read_text(encoding="utf-8-sig")

# 5. le pack interdit l'ajout : l'import est refusé, le bouton grisé ; l'export reste permis
pk = ws.pack
relire = type(pk).reload
def reload(*a, **k):
    x = relire(pk, *a, **k); pk.manifest["palettes"] = {"degrades": {"ajouter": False}}; return x
pk.reload = reload; pk.manifest["palettes"] = {"degrades": {"ajouter": False}}
try:
    ws.importer_degrades_csv(f)
    raise AssertionError("refus attendu")
except PermissionError:
    pass
dlg = dialogs.PalettesDialog(ws)
assert not dlg.degrades.b_import.isEnabled() and dlg.degrades.b_export.isEnabled()
pk.manifest["palettes"] = {}
dlg.degrades.remplir()
assert dlg.degrades.b_import.isEnabled()
dlg.deleteLater(); del dlg
app.processEvents()
# 6. choix des dégradés à importer : lecture, case par dégradé (déjà présents décochés), import des seuls cochés
from yacm_app.dialogs.bibliotheque_degrades import ImportDegradesDialog
f.write_text(EXEMPLE + "Nouveau;#010203;0.0;#040506;1.0\nBad;#zzz;0;#000000;1\n", encoding="utf-8")
lus, erreurs = ws.lire_degrades_csv(f)
assert [d["deja"] for d in lus] == [True, True, True, False] and len(erreurs) == 1, (lus, erreurs)
dlg2 = ImportDegradesDialog(lus, erreurs)
assert [d["nom"] for d in dlg2.choisis()] == ["Nouveau"] and dlg2.ok.text() == "Importer (1)" and dlg2.ok.isEnabled()
dlg2._tous(False)
assert not dlg2.choisis() and not dlg2.ok.isEnabled()
dlg2.liste.item(1).setCheckState(Qt.Checked)
assert [d["nom"] for d in dlg2.choisis()] == ["Émeraude vive"]
dlg2._tous(True)
assert len(dlg2.choisis()) == 4
dlg2.liste.item(0).setCheckState(Qt.Unchecked)
avant = len(ws._mes_degrades())
assert ws.importer_degrades([lus[3]]) == {"ajoutes": 1, "ignores": 0, "remplaces": 0} and len(ws._mes_degrades()) == avant + 1
dlg2.deleteLater(); del dlg2
print("OK degrades csv")
