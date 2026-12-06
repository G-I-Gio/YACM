"""Couleurs unies nommées : dossier `couleurs/` du pack et de l'utilisateur, jamais d'écrasement du pack, favoris nommés (migration des anciens favoris),
renommer / supprimer, menu de la pastille (sections, clic, clic droit)."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
app = QApplication([])
from yacm_app import ui, widgets_peinture
from yacm_app.workspace import Workspace
from yacm_engine import Pack

# 1. moteur : couleurs du pack et de l'utilisateur, ordre, validation, pas de remplacement d'une entrée du pack
src = Path(tempfile.mkdtemp()) / "cartes_classiques"
shutil.copytree(ROOT / "exemples" / "cartes_classiques", src)
(src / "couleurs").mkdir()
(src / "couleurs" / "sang.json").write_text(json.dumps({"nom": "Rouge sang", "couleur": "#8A0303", "ordre": 2}), encoding="utf-8")
(src / "couleurs" / "os.json").write_text(json.dumps({"nom": "Os", "couleur": "#e3dac9", "ordre": 1}), encoding="utf-8")
(src / "couleurs" / "cassee.json").write_text(json.dumps({"nom": "Cassée", "couleur": "pas une couleur"}), encoding="utf-8")
user = Path(tempfile.mkdtemp())
(user / "couleurs").mkdir()
(user / "couleurs" / "sang.json").write_text(json.dumps({"nom": "Rouge sang", "couleur": "#8a0303"}), encoding="utf-8")        # identique (casse près) : ignoré
(user / "couleurs" / "os.json").write_text(json.dumps({"nom": "Os", "couleur": "#ffffff"}), encoding="utf-8")                  # autre contenu : à part
(user / "couleurs" / "mienne.json").write_text(json.dumps({"nom": "Ma couleur", "couleur": "#112233"}), encoding="utf-8")
pk = Pack(src, user=user)
c = pk.couleurs_nommees
assert list(c)[:2] == ["os", "sang"], "triées par `ordre`"
assert c["sang"]["couleur"] == "#8a0303" and c["sang"]["_origine"] == "DATA"
assert "cassee" not in c and any("Couleur invalide" in e and "cassee.json" in e for e in pk.errors), pk.errors
assert c["os"]["_origine"] == "DATA" and c["os"]["couleur"] == "#e3dac9", "le pack n'est jamais remplacé"
assert c["os~userdata"]["nom"] == "Os (perso)" and c["os~userdata"]["_origine"] == "USERDATA"
assert c["mienne"]["_origine"] == "USERDATA"

# 2. espace de travail : enregistrer, renommer, supprimer ; identifiants générés ; le pack n'est jamais touché
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
cid = ws.save_couleur("#AA0000", "Rouge vif")
assert cid.startswith("rouge_vif-") and ws.couleurs_nommees[cid]["couleur"] == "#aa0000" and ws.couleurs_nommees[cid]["_origine"] == "USERDATA"
assert ws.peinture_couleur(cid) == {"type": "couleur", "couleur": "#aa0000", "nom": "Rouge vif"}
ws.renommer_couleur(cid, "Rouge très vif")
assert ws.couleurs_nommees[cid]["nom"] == "Rouge très vif" and ws.couleurs_nommees[cid]["couleur"] == "#aa0000"
assert len(list((ws.pack.user / "couleurs").glob("*.json"))) == 1, "renommer remplace sur place"
ws.pack.couleurs_nommees["du_pack"] = {"id": "du_pack", "nom": "Du pack", "couleur": "#010203", "_origine": "DATA"}        # simule une couleur livrée par le pack
ws.renommer_couleur("du_pack", "Pirate"); ws.supprimer_couleur("du_pack")
assert ws.couleurs_nommees["du_pack"]["nom"] == "Du pack", "une couleur du pack ne se renomme ni ne se supprime"
ws.supprimer_couleur(cid)
assert cid not in ws.couleurs_nommees and not list((ws.pack.user / "couleurs").glob("*.json"))
assert ws.peinture_couleur("absent") is None

# 3. favoris : nommés ; migration des anciens favoris (liste sans nom de config.json) ; basculer
ws.pack.reload()
ws.set_config("couleurs", {"favorites": ["#FF0000", "#00ff00"], "recentes": ["#123456"]})
assert sorted(ws.couleurs("favorites")) == ["#00ff00", "#ff0000"], "les anciens favoris deviennent mes couleurs"
mes = {e["couleur"]: e["nom"] for e in ws.couleurs_nommees.values() if e["_origine"] == "USERDATA"}
assert mes == {"#ff0000": "#FF0000", "#00ff00": "#00FF00"}, "nommés par leur code"
assert ws.config()["couleurs"]["favorites"] == [] and ws.couleurs("recentes") == ["#123456"], "migrés une seule fois, récentes intactes"
assert ws.basculer_favorite("#0000FF", "Bleu nuit") is True
assert {e["nom"] for e in ws.couleurs_nommees.values() if e["_origine"] == "USERDATA"} >= {"Bleu nuit"}
assert ws.basculer_favorite("#0000ff") is False and "#0000ff" not in ws.couleurs("favorites")
assert ws.basculer_favorite("#abcdef") is True and "#ABCDEF" in {e["nom"] for e in ws.couleurs_nommees.values()}, "sans nom : le code"
assert Workspace(user=tmp).couleurs("favorites"), "mémorisées d'une session à l'autre"

# 4. menu de la pastille : sections, noms, clic, clic droit
vus = {}
def faux_exec(self, *a):
    vus["menu"] = self
    vus["textes"] = [x.text() for x in self.actions() if not x.isSeparator()]
    if vus.get("agir"): vus["agir"](self)
    return None
widgets_peinture._MenuPeinture.exec = faux_exec
ws.save_couleur("#445566", "Gris bleu")
ws.pack.couleurs_nommees["du_pack"] = {"id": "du_pack", "nom": "Du pack", "couleur": "#010203", "_origine": "DATA", "ordre": 1}
b = widgets_peinture.PeintureButton(ws)
changes = []
b.changed.connect(changes.append)
b._menu()
t = vus["textes"]
assert t.index("Couleur unie…") < t.index("Couleurs du pack") < t.index("Du pack") < t.index("Favoris") < t.index("Gris bleu") < t.index("Récentes"), t
du_pack = next(x for x in vus["menu"].actions() if x.text() == "Du pack")
mien = next(x for x in vus["menu"].actions() if x.text() == "Gris bleu")
assert du_pack.data() is None and mien.data() == ("couleur", mien.data()[1]), "seules mes couleurs ont un clic droit"
mien.trigger()
assert changes[-1] == {"type": "couleur", "couleur": "#445566", "nom": "Gris bleu"} and ws.couleurs("recentes")[0] == "#445566"
assert b.text().strip() == "Gris bleu", "le bouton affiche le nom"
du_pack.trigger()
assert changes[-1]["couleur"] == "#010203" and changes[-1]["nom"] == "Du pack"
b.set_value({"type": "couleur", "couleur": "#abcdef"})
assert b.text().strip() == "#ABCDEF", "sans nom : le code"
# sans couleur du pack et sans favori : l'indication
ws2 = Workspace(user=tempfile.mkdtemp())
b2 = widgets_peinture.PeintureButton(ws2); b2._menu()
assert "Couleurs du pack" not in vus["textes"] and "Aucun pour l'instant (clic droit sur une couleur récente)" in vus["textes"]
# clic droit sur une couleur récente : ajouter aux favoris (nom demandé), retirer (après confirmation) ; jamais de menu dans le menu
QInputDialog.getText = staticmethod(lambda *a, **k: ("Bordeaux", True))
QTimer.singleShot = staticmethod(lambda *a, **k: None)
b._basculer_favorite("#800020")
assert "#800020" in ws.couleurs("favorites") and next(e for e in ws.couleurs_nommees.values() if e["couleur"] == "#800020")["nom"] == "Bordeaux"
QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
b._basculer_favorite("#777777")
assert "#777777" not in ws.couleurs("favorites"), "annulé : rien n'est ajouté"
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
b._basculer_favorite("#800020")
assert "#800020" in ws.couleurs("favorites"), "retrait refusé : la couleur reste"
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
b._basculer_favorite("#800020")
assert "#800020" not in ws.couleurs("favorites"), "déjà favori : retiré après confirmation"
# depuis le menu : le menu se ferme, puis (après coup) la question est posée et le menu rouvert
planifie = []
QTimer.singleShot = staticmethod(lambda ms, fn: planifie.append(fn))
QInputDialog.getText = staticmethod(lambda *a, **k: ("Lie de vin", True))
class FauxMenu:
    fermes = 0
    def close(self): FauxMenu.fermes += 1
rouverts = []
b._menu = lambda: rouverts.append(1)
b._basculer_depuis_menu("#5a1020", FauxMenu())
assert FauxMenu.fermes == 1 and len(planifie) == 1 and "#5a1020" not in ws.couleurs("favorites"), "rien ne se passe avant la fin du clic"
planifie[0]()
assert "#5a1020" in ws.couleurs("favorites") and rouverts == [1], "ajouté, menu rouvert"
# clic droit sur une des miennes : renommer / supprimer
cid = mien.data()[1]
QInputDialog.getText = staticmethod(lambda *a, **k: ("Ardoise", True))
b._gerer("couleur", "renommer", cid)
assert ws.couleurs_nommees[cid]["nom"] == "Ardoise"
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
b._gerer("couleur", "supprimer", cid)
assert cid not in ws.couleurs_nommees
print("OK")
