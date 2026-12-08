"""Dégradés et couleurs personnalisés : un dégradé du pack n'est jamais écrasé, identifiants générés, sections du menu, favoris et récentes,
copie dans le projet et dans les fichiers exportés."""
import json, os, sys, tempfile, zipfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QInputDialog
app = QApplication([])
from yacm_app.liste_degrades import ListeDegrades
from yacm_app import ui, dialogs, widgets_peinture
from yacm_app.workspace import Workspace
from yacm_engine import fichiers
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
pk = ws.pack
assert "or_vif" in ws.degrades and ws.degrades["or_vif"]["_origine"] == "DATA"
or_vif = ws.peinture_degrade("or_vif")
keep = []
_GD = dialogs.GradientDialog
dialogs.GradientDialog = lambda *a, **k: (keep.append(_GD(*a, **k)), keep[-1])[1]

# 1. modifier un dégradé du pack : copie « (perso) », non enregistrée d'office, l'original reste en place
d = dialogs.GradientDialog(ws, or_vif, mode="copie", cible_id="or_vif")
assert d.ed_name.text().endswith("(perso)") and not d.chk_save.isChecked()
d.stops[0]["couleur"] = "#123456"
d.accept()
assert not list((pk.user / "degrades").glob("*.json")) if (pk.user / "degrades").exists() else True, "rien d'enregistré sans demande"
assert ws.degrades["or_vif"]["stops"] == json.loads((pk.dir / "degrades" / "or_vif.json").read_text())["stops"]

# 2. l'enregistrer : nouvelle entrée, identifiant « nom-identifiant », le pack intact
d = dialogs.GradientDialog(ws, or_vif, mode="copie", cible_id="or_vif")
d.stops[0]["couleur"] = "#123456"; d.chk_save.setChecked(True); d.ed_name.setText("Mon or"); d.accept()
mine = [k for k, v in ws.degrades.items() if v["_origine"] == "USERDATA"]
assert len(mine) == 1 and mine[0].startswith("mon_or-") and len(mine[0]) == len("mon_or-") + 6, mine
assert ws.degrades["or_vif"]["_origine"] == "DATA" and ws.degrades[mine[0]]["nom"] == "Mon or" and d.saved_id == mine[0]
did = mine[0]
# même nom deux fois : refusé, on propose de remplacer ou de choisir un autre nom (jamais deux entrées de même nom)
reponses = []
class Faux:
    Question, AcceptRole, DestructiveRole, RejectRole = 4, 0, 1, 2
    def __init__(self, *a, **k): self.boutons = {}
    def addButton(self, texte, role): self.boutons[texte] = object(); return self.boutons[texte]
    def setInformativeText(self, t): pass
    def exec(self): self.reponse = reponses.pop(0)
    def clickedButton(self): return self.boutons[self.reponse]
dialogs.degrade.QMessageBox = Faux
dialogs.nom_pris.QMessageBox = Faux
d2 = dialogs.GradientDialog(ws, ws.peinture_degrade(did), mode="nouveau"); d2.ed_name.setText("mon  OR"); reponses.append("Choisir un autre nom"); d2.accept()
assert len([k for k, v in ws.degrades.items() if v["_origine"] == "USERDATA"]) == 1 and d2.result() == 0, "autre nom demandé : la fenêtre reste ouverte"
d2.ed_name.setText("Mon or 2"); d2.accept()
assert len([k for k, v in ws.degrades.items() if v["_origine"] == "USERDATA"]) == 2

# 3. modifier l'un des miens depuis une carte : remplacer ou créer un nouveau
d = dialogs.GradientDialog(ws, ws.peinture_degrade(did), mode="copie", cible_id=did)
assert not d.chk_save.isChecked() and d.ed_name.text() == "Mon or"
d.stops[1]["couleur"] = "#00ff00"; d.chk_save.setChecked(True); reponses.append("Remplacer l'ancien"); d.accept()
assert ws.degrades[did]["stops"][1]["couleur"] == "#00ff00" and len([k for k, v in ws.degrades.items() if v["_origine"] == "USERDATA"]) == 2
d = dialogs.GradientDialog(ws, ws.peinture_degrade(did), mode="copie", cible_id=did)
d.stops[1]["couleur"] = "#0000ff"; d.chk_save.setChecked(True); d.ed_name.setText("Mon or bis"); reponses.append("Créer un nouveau dégradé"); d.accept()
assert len([k for k, v in ws.degrades.items() if v["_origine"] == "USERDATA"]) == 3 and ws.degrades[did]["stops"][1]["couleur"] == "#00ff00"
d = dialogs.GradientDialog(ws, ws.peinture_degrade(did), mode="copie", cible_id=did)
d.chk_save.setChecked(True); reponses.append("Annuler"); d.accept()
assert len([k for k, v in ws.degrades.items() if v["_origine"] == "USERDATA"]) == 3, "annulé : rien de nouveau"

# 4. depuis la bibliothèque : remplacé sur place, renommé, supprimé ; jamais ceux du pack
d = dialogs.GradientDialog(ws, ws.peinture_degrade(did), mode="bibliotheque", cible_id=did); d.stops[0]["couleur"] = "#abcdef"; d.accept()
assert ws.degrades[did]["stops"][0]["couleur"] == "#abcdef"
ws.renommer_degrade(did, "Renommé"); assert ws.degrades[did]["nom"] == "Renommé"
ws.supprimer_degrade("or_vif"); assert "or_vif" in ws.degrades and (pk.dir / "degrades" / "or_vif.json").exists()
ws.supprimer_degrade(did); assert did not in ws.degrades

# 5. migration : un ancien fichier perso qui portait l'identifiant d'un dégradé du pack ne le masque plus
(pk.user / "degrades").mkdir(parents=True, exist_ok=True)
(pk.user / "degrades" / "or_vif.json").write_text(json.dumps({"id": "or_vif", "nom": "Or vif", "ordre": 500, "stops": [{"pos": 0, "couleur": "#111111"}, {"pos": 1, "couleur": "#222222"}]}))
ws.reload()
assert ws.degrades["or_vif"]["_origine"] == "DATA" and ws.degrades["or_vif"]["stops"][0]["couleur"] != "#111111"
vieux = ws.degrades["or_vif~userdata"]
assert vieux["_origine"] == "USERDATA" and vieux["nom"] == "Or vif (perso)"
(pk.user / "degrades" / "or_vif.json").unlink(); ws.reload()

# 6. correspondance d'un dégradé appliqué avec la bibliothèque
assert ws.degrade_de(or_vif)[0] == "or_vif"
assert ws.degrade_de({"type": "degrade", "stops": [{"pos": 0, "couleur": "#010203"}, {"pos": 1, "couleur": "#030201"}]}) is None

# 7. couleurs : récentes (30 au plus, sans doublon, la dernière en tête) et favorites
for i in range(35):
    ws.noter_couleur(f"#{i:02x}{i:02x}{i:02x}")
ws.noter_couleur("#000000")
r = ws.couleurs("recentes")
assert len(r) == 30 and r[0] == "#000000" and len(set(r)) == 30 and "#050505" not in r
assert ws.basculer_favorite("#FF0000") is True and ws.couleurs("favorites") == ["#ff0000"]
assert ws.basculer_favorite("#ff0000") is False and ws.couleurs("favorites") == []
for i in range(35):
    ws.basculer_favorite(f"#0000{i:02x}")
assert len(ws.couleurs("favorites")) == 35, "mes couleurs ne sont plus limitées à 30 (seules les récentes le sont)"
for i in range(35):
    ws.basculer_favorite(f"#0000{i:02x}")
assert ws.couleurs("favorites") == []
assert Workspace(user=tmp).couleurs("recentes") == r, "mémorisées d'une session à l'autre"

# 8. le projet garde une copie de mes dégradés ; le fichier exporté les emporte (sous-ensemble utilisé en minimal, tout en complet)
p = ws.create_project("Test"); ws.open_project(p.name)
did = ws.save_degrade({"stops": [{"pos": 0, "couleur": "#fedcba"}, {"pos": 1, "couleur": "#654321"}]}, "Pour le projet")
assert (p / "ressources" / "degrades" / f"{did}.json").exists() and ws.degrades[did]["_origine"] == "USERDATA", "dédoublonné : reste « à moi »"
autre = ws.save_degrade({"stops": [{"pos": 0, "couleur": "#999999"}, {"pos": 1, "couleur": "#111111"}]}, "Pas utilisé")
carte = ws.new_card("evenement_simple"); carte["valeurs"]["titre.peinture"] = ws.peinture_degrade(did)
ws.save_card(carte, p / "c1.yacmcard")
f = tmp / "t.yacmcard"; fichiers.write_card(f, carte, ws.pack, "minimal")
noms = zipfile.ZipFile(f).namelist()
assert f"pack/degrades/{did}.json" in noms and f"pack/degrades/{autre}.json" not in noms, [n for n in noms if "degrades" in n]
f2 = tmp / "t2.yacmcard"; fichiers.write_card(f2, carte, ws.pack, "complet")
assert f"pack/degrades/{autre}.json" in zipfile.ZipFile(f2).namelist()

# 9. ouvert chez quelqu'un d'autre : le dégradé du fichier apparaît « Dégradés de ce fichier », pas chez moi en double
ws2 = Workspace(user=tempfile.mkdtemp())
from yacm_engine import fichiers as F
couche = Path(tempfile.mkdtemp()); F.extract_assets(f, couche, ws2.pack)
ws2.pack.set_layers([couche])
assert ws2.degrades[did]["_origine"] == "FICHIER"

# 10. menu de la pastille : sections, mes dégradés repérés, favoris et récentes ; clic sur une couleur
vus = {}
def faux_exec(self, *a):
    vus["menu"] = self
    vus["textes"] = [(x.isSeparator(), x.text()) for x in self.actions()]
    if "agir" in vus: vus["agir"](self)
    return None
widgets_peinture._MenuPeinture.exec = faux_exec
ws.save_degrade({"stops": [{"pos": 0, "couleur": "#aa0000"}, {"pos": 1, "couleur": "#00aa00"}]}, "Perso A")
b = widgets_peinture.PeintureButton(ws); keep.append(b)
changes = []
b.changed.connect(changes.append)
b.set_value(ws.peinture_degrade("or_vif"))
b._menu()
t = [x for sep, x in vus["textes"]]
assert t.index("Couleur unie…") < t.index("Favoris") < t.index("Récentes")
assert "Modifier ce dégradé…" in t and "Nouveau dégradé…" in t
liste = next(x.defaultWidget() for x in vus["menu"].actions() if hasattr(x, "defaultWidget") and isinstance(x.defaultWidget(), ListeDegrades))
titres = [v for g, v in liste.modele.lignes if g == "titre"]
assert titres.index("Dégradés du pack") < titres.index("Mes dégradés") and "Dégradés de ce fichier" not in titres, titres
perso = next(i for i, e in ws.degrades.items() if e["nom"] == "Perso A")
assert ("degrade", perso) in liste.modele.lignes and ("degrade", "or_vif") in liste.modele.lignes
# clic sur une couleur de la grille
vus["agir"] = lambda m: m.choisir_couleur("#abcdef")
b._menu(); assert changes[-1] == {"type": "couleur", "couleur": "#abcdef"} and ws.couleurs("recentes")[0] == "#abcdef"
# clic droit sur mon dégradé : renommer
vus["agir"] = lambda m: setattr(m, "demande", ("degrade", "renommer", perso))
QInputDialog_orig = QInputDialog.getText
QInputDialog.getText = staticmethod(lambda *a, **k: ("Nom changé", True))
b._menu(); assert ws.degrades[perso]["nom"] == "Nom changé"
QInputDialog.getText = QInputDialog_orig
# choisir un de mes dégradés dans la liste : le projet ouvert en garde une copie, il passe en tête des récents
vus["agir"] = lambda m: m.choisir_degrade(perso)
b._menu()
assert ws.recents_degrades()[0] == perso
assert (p / "ressources" / "degrades" / f"{perso}.json").exists() and changes[-1]["type"] == "degrade"
print("OK")
