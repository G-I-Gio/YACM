"""Droits du créateur de pack sur les palettes : `palettes.degrades.ajouter` / `palettes.couleurs.ajouter` (création), `modifiable` d'un dégradé du pack ;
validation du manifeste ; refus dans l'API et dans l'interface ; ce que l'utilisateur possède déjà reste utilisable."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.dialogs import GradientDialog
from yacm_app.workspace import Workspace
from yacm_engine import droits_palettes
from yacm_engine.check import check_pack

# 1. module : défauts permissifs, lecture, validation
assert droits_palettes.peut_ajouter({}, "degrades") and droits_palettes.peut_ajouter({"palettes": {"couleurs": {"ajouter": True}}}, "couleurs")
assert not droits_palettes.peut_ajouter({"palettes": {"degrades": {"ajouter": False}}}, "degrades")
assert droits_palettes.peut_ajouter({"palettes": {"degrades": {"ajouter": False}}}, "couleurs"), "chaque genre a son droit"
assert droits_palettes.est_modifiable({"_origine": "DATA"}) and not droits_palettes.est_modifiable({"_origine": "DATA", "modifiable": False})
assert droits_palettes.est_modifiable({"_origine": "USERDATA", "modifiable": False}), "ce qui est à l'utilisateur se modifie toujours"
assert not droits_palettes.est_modifiable(None)
assert droits_palettes.erreurs({}) == [] and droits_palettes.erreurs({"palettes": {"degrades": {"ajouter": False}}}) == []
assert len(droits_palettes.erreurs({"palettes": {"degrades": {"ajouter": "non"}}})) == 1
assert len(droits_palettes.erreurs({"palettes": {"couleur": {}}})) == 1 and len(droits_palettes.erreurs({"palettes": 3})) == 1

# 2. espace de travail : tout est permis par défaut ; l'utilisateur crée deux entrées avant que le pack ne ferme les droits
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
stops = [{"pos": 0.0, "couleur": "#112233"}, {"pos": 1.0, "couleur": "#445566"}]
did = ws.save_degrade({"stops": stops}, "Mien")
cid = ws.save_couleur("#aa0000", "Rouge")
assert ws.peut_ajouter("degrades") and ws.peut_ajouter("couleurs")

def regle(palettes):
    """Impose `palettes` au manifeste, y compris après chaque rechargement du pack (qui relit pack.json)."""
    pk = ws.pack
    relire = type(pk).reload
    def reload(*a, **k):
        r = relire(pk, *a, **k)
        pk.manifest["palettes"] = palettes
        return r
    pk.reload = reload
    pk.manifest["palettes"] = palettes


regle({"degrades": {"ajouter": False}, "couleurs": {"ajouter": False}})
assert check_pack(ws.pack) == [] or not any("palettes" in e for e in check_pack(ws.pack))
for essai in (lambda: ws.save_degrade({"stops": stops}, "Autre"), lambda: ws.save_couleur("#00ff00", "Vert"), lambda: ws.basculer_favorite("#0000ff", "Bleu")):
    try:
        essai()
    except PermissionError:
        continue
    raise AssertionError("une création interdite doit être refusée")
assert ws.save_degrade({"stops": stops}, "Mien renommé", did) == did and ws.degrades[did]["nom"] == "Mien renommé", "remplacer le sien reste permis"
ws.renommer_couleur(cid, "Rouge 2")
assert ws.couleurs_nommees[cid]["nom"] == "Rouge 2"
ws.set_config("couleurs", {"favorites": ["#123456"]})
assert "#123456" in ws.couleurs("favorites"), "la reprise des anciens favoris n'est pas bloquée"
assert ws.basculer_favorite("#aa0000") is False, "retirer un favori reste permis"
ws.supprimer_degrade(did)
assert did not in ws.degrades

# 3. dégradé verrouillé du pack
ws.pack.degrades["verrou"] = {"id": "verrou", "nom": "Verrou", "stops": stops, "modifiable": False, "_origine": "DATA"}
ws.pack.degrades["libre"] = {"id": "libre", "nom": "Libre", "stops": stops, "_origine": "DATA"}
assert not ws.degrade_modifiable("verrou") and ws.degrade_modifiable("libre") and ws.degrade_modifiable(None)

# 4. éditeur : sans droit d'ajout, pas de case « Enregistrer dans mes dégradés »
dlg = GradientDialog(ws, {"type": "degrade", "nom": "x", "stops": stops}, None, mode="nouveau")
assert dlg.chk_save.isHidden() and not dlg.chk_save.isChecked()
regle({})
dlg = GradientDialog(ws, {"type": "degrade", "nom": "x", "stops": stops}, None, mode="nouveau")
assert not dlg.chk_save.isHidden() and dlg.chk_save.isChecked()
print("OK droits palettes")
