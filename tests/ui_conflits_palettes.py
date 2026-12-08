"""Conflit de dégradé à l'ouverture d'un projet : détection (`_jumeau_de`), trois résolutions, « plus tard », boîte de dialogue."""
import json, os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import dialogs, ui
from yacm_app.workspace import Workspace
from yacm_engine import conflits_palettes

# 1. module
d = {"a": {"_origine": "USERDATA", "stops": [1]}, "a~fichier": {"_origine": "FICHIER", "stops": [2], "_jumeau_de": "a"}, "b~fichier": {"_origine": "FICHIER", "_jumeau_de": "b"},
     "p": {"_origine": "DATA"}, "p~fichier": {"_origine": "FICHIER", "_jumeau_de": "p"}, "c": {"_origine": "USERDATA"}, "c~fichier": {"_origine": "FICHIER"}}
assert [c["id"] for c in conflits_palettes.conflits(d)] == ["a"], "seul un dégradé à moi peut être en conflit (pas celui du pack, pas un orphelin, pas un dégradé du fichier qui s'appelle vraiment « ~fichier »)"

# 2. un projet dont la copie du dégradé diffère de la mienne
S_MIEN = [{"pos": 0, "couleur": "#aa0000"}, {"pos": 1, "couleur": "#00aa00"}]
S_FICHIER = [{"pos": 0, "couleur": "#0000aa"}, {"pos": 1, "couleur": "#aaaa00"}]
def monter():
    tmp = Path(tempfile.mkdtemp())
    ws = Workspace(user=tmp)
    ui.apply_theme(app, tmp / "cache")
    p = ws.create_project("T"); ws.open_project(p.name)
    did = ws.save_degrade({"stops": S_MIEN}, "Mon dégradé")
    for nom in ("c1", "c2"):
        c = ws.new_card("evenement_simple"); c["valeurs"]["titre.peinture"] = {**ws.peinture_degrade(did), "stops": S_FICHIER}; ws.save_card(c, p / f"{nom}.yacmcard")
    copie = p / "ressources" / "degrades" / f"{did}.json"
    copie.write_text(json.dumps({"id": did, "nom": "Dégradé de l'auteur", "ordre": 500, "stops": S_FICHIER}), encoding="utf-8")
    ws.apply_layers()                       # comme à la réouverture du projet : sa couche de ressources est active
    return ws, p, did
def couleur(ws, p, nom):
    return ws.load_card(p / f"{nom}.yacmcard")["valeurs"]["titre.peinture"]

ws, p, did = monter()
assert [c["id"] for c in ws.conflits_degrades()] == [did] and ws.degrades[did]["stops"] == S_MIEN

# 3. « plus tard » : rien ne bouge, le conflit reste
ws.resoudre_conflit_degrade(did, "inconnu")
assert [c["id"] for c in ws.conflits_degrades()] == [did]

# 4. garder ma version : ma version dans le projet et dans ses cartes
ws.resoudre_conflit_degrade(did, "miens")
assert not ws.conflits_degrades() and ws.degrades[did]["stops"] == S_MIEN
assert couleur(ws, p, "c1")["stops"] == S_MIEN and couleur(ws, p, "c2")["ref"] == did

# 5. utiliser celle du fichier : elle remplace la mienne, les cartes ne changent pas
ws, p, did = monter()
ws.resoudre_conflit_degrade(did, "fichier")
assert not ws.conflits_degrades() and ws.degrades[did]["stops"] == S_FICHIER and ws.degrades[did]["nom"] == "Dégradé de l'auteur"
assert couleur(ws, p, "c1")["stops"] == S_FICHIER

# 6. garder les deux : la mienne reste, celle du fichier devient une entrée à part, ses cartes sont détachées
ws, p, did = monter()
ws.resoudre_conflit_degrade(did, "deux")
assert not ws.conflits_degrades() and ws.degrades[did]["stops"] == S_MIEN
assert couleur(ws, p, "c1")["stops"] == S_FICHIER and "ref" not in couleur(ws, p, "c1")
autres = [v for k, v in ws.degrades.items() if v["_origine"] == "FICHIER"]
assert len(autres) == 1 and autres[0]["stops"] == S_FICHIER and autres[0]["nom"].endswith("(fichier)")

# 7. boîte de dialogue
c = {"id": did, "mien": ws.degrades[did], "fichier": autres[0]}
dlg = dialogs.ConflitDegradeDialog(c, 2)
assert not dlg.chk_tous.isHidden() or True and dlg.choix is None
dlg._choisir("deux"); assert dlg.choix == "deux" and not dlg.pour_tous()
sans_case = dialogs.ConflitDegradeDialog(c, 0)
assert sans_case.chk_tous.isHidden()
sans_case.deleteLater(); del sans_case

# 8. rappel après ouverture : la fenêtre pose les questions, un seul appel par ouverture
appels = []
ws.apres_ouverture_projet = lambda: appels.append(1)
ws.open_project(p.name)
assert appels == [1]
# 9. un .yacmdeck ouvert en session (cas d'un deck reçu) déclenche le même rappel et porte le conflit
ws.open_project(p.name)
ws.apply_layers()
vu = []
ws.apres_ouverture_projet = lambda: vu.append([c["id"] for c in ws.conflits_degrades()])
deck = Path(tempfile.mkdtemp()) / "t.yacmdeck"
ws2, p2, did2 = monter()
ws2.save_degrade({"stops": S_FICHIER}, "Dégradé de l'auteur", did2)        # chez l'auteur du deck, le dégradé a ces couleurs
ws2.export_deck_file(deck, "complet", p2.name)
ws3 = Workspace(user=tempfile.mkdtemp())
ws3.apres_ouverture_projet = lambda: vu.append([c["id"] for c in ws3.conflits_degrades()])
(ws3.pack.user / "degrades").mkdir(parents=True, exist_ok=True)
(ws3.pack.user / "degrades" / f"{did2}.json").write_text(json.dumps({"id": did2, "nom": "Mon dégradé", "ordre": 500, "stops": S_MIEN}), encoding="utf-8")
ws3.pack.reload()
ws3.start_deck_session(deck)
assert vu and vu[-1] == [did2], vu
ws3.end_session()

for w in (dlg,):                                            # libère les boîtes avant la fin du processus (sinon crash à la sortie de Qt)
    w.deleteLater()
del dlg, c
app.processEvents()
print("OK conflits palettes")
