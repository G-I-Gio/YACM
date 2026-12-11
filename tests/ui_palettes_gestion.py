"""Fenêtre « Dégradés et couleurs » : liste par origine, actions permises / refusées avec la raison, duplication, modification, suppression."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import dialogs, ui
from yacm_app.dialogs import palettes_dialog
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
ws.pack.degrades["verrou"] = {"id": "verrou", "nom": "Verrou", "stops": ws.degrades["or_vif"]["stops"], "modifiable": False, "_origine": "DATA"}

# 1. règles : le pack se duplique mais ne se modifie pas ; le verrou a sa raison ; le mien se gère
assert ws.raison_refus("degrades", "nouveau") is None and ws.raison_refus("degrades", "dupliquer", "or_vif") is None
assert "dupliquez" in ws.raison_refus("degrades", "modifier", "or_vif") and "verrouillée" in ws.raison_refus("degrades", "modifier", "verrou")
assert ws.raison_refus("degrades", "supprimer", "or_vif") and ws.raison_refus("degrades", "modifier", "absent") == "Choisissez d'abord une entrée."

# 2. dupliquer une entrée du pack : une entrée à moi, « (copie) », mêmes repères ; sans modifier l'original
copie = ws.dupliquer_entree("degrades", "or_vif")
assert ws.degrades[copie]["_origine"] == "USERDATA" and ws.degrades[copie]["nom"] == "Or vif (copie)" and ws.degrades[copie]["stops"] == ws.degrades["or_vif"]["stops"]
assert ws.raison_refus("degrades", "modifier", copie) is None and ws.raison_refus("degrades", "supprimer", copie) is None
cid = ws.save_couleur("#aa0000", "Rouge")
c2 = ws.dupliquer_entree("couleurs", cid)
assert ws.couleurs_nommees[c2]["nom"] == "Rouge (copie)"
ws.modifier_couleur(cid, "#00ff00")
assert ws.couleurs_nommees[cid]["couleur"] == "#00ff00" and ws.couleurs_nommees[cid]["nom"] == "Rouge"

# 3. le pack ferme l'ajout : plus de nouveau ni de duplication, mais le reste de ce qui est à moi se gère encore
pk = ws.pack
relire = type(pk).reload
def reload(*a, **k):
    r = relire(pk, *a, **k); pk.manifest["palettes"] = {"degrades": {"ajouter": False}, "couleurs": {"ajouter": False}}; return r
pk.reload = reload; pk.manifest["palettes"] = {"degrades": {"ajouter": False}, "couleurs": {"ajouter": False}}
assert "n'autorise pas" in ws.raison_refus("degrades", "nouveau") and "n'autorise pas" in ws.raison_refus("couleurs", "dupliquer", cid)
for essai in (lambda: ws.dupliquer_entree("degrades", "or_vif"), lambda: ws.modifier_couleur("absent", "#000000")):
    try:
        essai()
    except PermissionError:
        continue
    raise AssertionError("refus attendu")
assert ws.raison_refus("degrades", "renommer", copie) is None

ws.pack.degrades["verrou"] = {"id": "verrou", "nom": "Verrou", "stops": ws.degrades["or_vif"]["stops"], "modifiable": False, "_origine": "DATA"}   # le rechargement du pack l'a retiré
# 4. la fenêtre : sections par origine, boutons grisés selon la sélection et le droit
dlg = dialogs.PalettesDialog(ws)
onglet = dlg.degrades
ids = [i for _, i in onglet.modele.lignes]
assert "or_vif" in ids and copie in ids and "verrou" in ids and dlg.windowTitle() == "Dégradés et couleurs", ids
k = ids.index("verrou")
assert "🔒" in onglet.modele.data(onglet.modele.index(k)) and "🔒" not in onglet.modele.data(onglet.modele.index(ids.index("or_vif")))
assert not onglet.boutons["nouveau"].isEnabled() and "n'autorise pas" in onglet.raison.text(), "ajout fermé : nouveau grisé, raison affichée"
def choisir(o, ident):
    if hasattr(o, "selectionner"):
        o.selectionner(ident)
        assert o.ident() == ident, ident
        return
    for i in range(o.liste.count()):
        if o.liste.item(i).data(0x0100) == ident:
            o.liste.setCurrentRow(i); return
    raise AssertionError(ident)
choisir(onglet, "or_vif")
assert not onglet.boutons["modifier"].isEnabled() and not onglet.boutons["supprimer"].isEnabled() and not onglet.boutons["dupliquer"].isEnabled()
choisir(onglet, copie)
assert onglet.boutons["modifier"].isEnabled() and onglet.boutons["renommer"].isEnabled() and onglet.boutons["supprimer"].isEnabled()

# 5. suppression et renommage depuis la fenêtre (boîtes simulées)
from PySide6.QtWidgets import QMessageBox
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
onglet.agir("supprimer")
assert copie not in ws.degrades
palettes_dialog.QInputDialog.getText = staticmethod(lambda *a, **k: ("Écarlate", True))
choisir(dlg.couleurs, cid)
dlg.couleurs.agir("renommer")
assert ws.couleurs_nommees[cid]["nom"] == "Écarlate"
# 6. cases à cocher : dupliquer, exporter et supprimer en masse
pk.reload = lambda *a, **k: relire(pk, *a, **k)           # le pack rouvre l'ajout
pk.manifest["palettes"] = {}
for k in range(3):
    ws.save_degrade({"stops": ws.degrades["or_vif"]["stops"]}, f"Lot {k}")
dlg = dialogs.PalettesDialog(ws)
onglet = dlg.degrades
mes = [i for i, e in ws.degrades.items() if e["_origine"] == "USERDATA" and e["nom"].startswith("Lot ")]
assert len(mes) == 3
def selectionner(onglet, *idents):
    onglet.liste.clearSelection()
    sm = onglet.liste.selectionModel()
    for k, (_, i) in enumerate(onglet.modele.lignes):
        if i in idents:
            sm.select(onglet.modele.index(k), sm.SelectionFlag.Select)
selectionner(onglet, *mes[:2], "or_vif")
assert sorted(onglet.cibles()) == sorted(mes[:2] + ["or_vif"]), "cibles = les sélectionnés"
assert onglet.boutons["supprimer"].isEnabled(), "le pack n'est pas supprimable mais deux des miens le sont"
onglet.agir("supprimer")
assert mes[0] not in ws.degrades and mes[1] not in ws.degrades and mes[2] in ws.degrades and "or_vif" in ws.degrades, "seuls les miens sélectionnés partent"
onglet.liste.selectAll()
assert len(onglet.cibles()) == len(ws.degrades) and onglet.boutons["supprimer"].isEnabled()
onglet.liste.clearSelection()
choisir(onglet, "or_vif")
assert onglet.cibles() == ["or_vif"] and not onglet.boutons["supprimer"].isEnabled(), "l'entrée choisie"
nb = len(ws.degrades)
onglet.agir("dupliquer")
assert len(ws.degrades) == nb + 1, "dupliquer un dégradé du pack"
assert ws.exporter_degrades_csv(tmp / "sel.csv", idents=["or_vif", mes[2]]) == 2
dlg.deleteLater(); del dlg, onglet
app.processEvents()
print("OK gestion palettes")
