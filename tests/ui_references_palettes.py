"""Lien carte → dégradé de l'utilisateur (`ref`) : posé au choix dans la bibliothèque, suivi par « Pour toutes les cartes »,
perdu par « Seulement cette carte » (copie détachée), propagé quand on modifie le dégradé depuis la bibliothèque."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import dialogs, ui
from yacm_app.workspace import Workspace
from yacm_engine import references_palettes as refs

# 1. module : compter, remplacer (partout dans la carte), détacher
pe = {"type": "degrade", "nom": "A", "stops": [{"pos": 0, "couleur": "#111111"}], "ref": "a-1"}
card = {"valeurs": {"x.peinture": pe, "y.peinture": {"type": "couleur", "couleur": "#fff"}, "z": {"type": "degrade", "stops": [], "ref": "autre"}},
        "objets": [{"id": 1, "peinture": dict(pe)}]}
assert refs.compte(card, "a-1") == 2 and refs.compte(card, "autre") == 1 and refs.compte(card, "absent") == 0
neuf = {"type": "degrade", "nom": "A2", "stops": [{"pos": 0, "couleur": "#222222"}], "ref": "a-1"}
assert refs.remplacer(card, "a-1", neuf) == 2 and card["valeurs"]["x.peinture"]["stops"][0]["couleur"] == "#222222"
assert card["objets"][0]["peinture"]["nom"] == "A2" and card["valeurs"]["z"]["ref"] == "autre", "les autres liens ne bougent pas"
assert "ref" not in refs.detacher(neuf) and neuf["ref"] == "a-1"

# 2. espace de travail : la peinture d'un dégradé à moi porte sa référence, pas celle du pack
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
assert "ref" not in ws.peinture_degrade("or_vif"), "un dégradé du pack n'est pas lié"
p = ws.create_project("Test"); ws.open_project(p.name)
did = ws.save_degrade({"stops": [{"pos": 0, "couleur": "#aa0000"}, {"pos": 1, "couleur": "#00aa00"}]}, "Mon dégradé")
assert ws.peinture_degrade(did)["ref"] == did
for nom in ("c1", "c2"):
    c = ws.new_card("evenement_simple"); c["valeurs"]["titre.peinture"] = ws.peinture_degrade(did); ws.save_card(c, p / f"{nom}.yacmcard")
c3 = ws.new_card("evenement_simple"); c3["valeurs"]["titre.peinture"] = refs.detacher(ws.peinture_degrade(did)); ws.save_card(c3, p / "c3.yacmcard")
assert sorted(f.name for f in ws.cartes_utilisant(did)) == ["c1.yacmcard", "c2.yacmcard"]

# 3. éditeur depuis une carte : trois portées (boîte simulée)
reponses = []
class Faux:
    Question, AcceptRole, DestructiveRole, RejectRole = 4, 0, 1, 2
    def __init__(self, *a, **k): self.boutons = {}
    def setInformativeText(self, t): self.info = t
    def addButton(self, texte, role): self.boutons[texte] = object(); return self.boutons[texte]
    def exec(self): self.reponse = reponses.pop(0)
    def clickedButton(self): return self.boutons[self.reponse]
dialogs.degrade.QMessageBox = Faux
dialogs.nom_pris.QMessageBox = Faux

garde = []                                                # les fenêtres restent vivantes : pas de destruction Qt pendant un ramasse-miettes
def modifier(couleur, reponse, nom=None):
    d = dialogs.GradientDialog(ws, ws.peinture_degrade(did), mode="copie", cible_id=did)
    garde.append(d)
    d.stops[1]["couleur"] = couleur
    if nom:
        d.ed_name.setText(nom)                                # un nouveau dégradé ne peut pas reprendre le nom de l'ancien
    reponses.append(reponse)
    d.accept()
    return d

d = modifier("#0000ff", "Seulement cette carte")
assert "ref" not in d.result_value() and d.result_value()["stops"][1]["couleur"] == "#0000ff", "copie détachée"
assert ws.degrades[did]["stops"][1]["couleur"] == "#00aa00", "la bibliothèque n'a pas bougé"
d = modifier("#0000ff", "Annuler")
assert not d.result() and ws.degrades[did]["stops"][1]["couleur"] == "#00aa00", "annulé : rien ne change"
d = modifier("#123456", "Créer un nouveau dégradé", "Autre dégradé")
assert d.result_value()["ref"] != did and ws.degrades[did]["stops"][1]["couleur"] == "#00aa00", "un nouveau dégradé, lié à lui"
d = modifier("#ffcc00", "Pour toutes les cartes")
assert d.result_value()["ref"] == did and ws.degrades[did]["stops"][1]["couleur"] == "#ffcc00"
for nom, attendu in (("c1", "#ffcc00"), ("c2", "#ffcc00"), ("c3", "#00aa00")):
    v = ws.load_card(p / f"{nom}.yacmcard")["valeurs"]["titre.peinture"]
    assert v["stops"][1]["couleur"] == attendu, (nom, v)
assert "ref" not in ws.load_card(p / "c3.yacmcard")["valeurs"]["titre.peinture"], "la copie détachée reste détachée"

# 4. depuis la bibliothèque : modification explicite, tout ce qui référence suit sans question
d = dialogs.GradientDialog(ws, ws.peinture_degrade(did), mode="bibliotheque", cible_id=did)
garde.append(d)
d.stops[0]["couleur"] = "#abcdef"; d.accept()
assert ws.load_card(p / "c1.yacmcard")["valeurs"]["titre.peinture"]["stops"][0]["couleur"] == "#abcdef"
assert ws.load_card(p / "c3.yacmcard")["valeurs"]["titre.peinture"]["stops"][0]["couleur"] == "#aa0000"
print("OK références palettes")
