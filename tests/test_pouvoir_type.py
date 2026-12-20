"""Carte de pouvoir : « Couleur de fond » derrière le parchemin transparent, type de pouvoir modifiable (texte libre, couleur qui suit le type, éléments déplaçables)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine.graph import render_card

ws = Workspace(user=Path(tempfile.mkdtemp()) / "u")
g = ws.pack.types["pouvoir"]["graphe"]
assert g["fond_couleur"]["nom"] == "Couleur de fond" and "type_bandeau" in g and g["type"]["noeud"] == "texte_choix"
assert ws.pack.types["pouvoir"]["pile"].index("fond_couleur") < ws.pack.types["pouvoir"]["pile"].index("fond")


def rendu(**v):
    c = ws.new_card("pouvoir_parchemin")
    c["valeurs"].update({"titre.texte": "TEST", **v})
    img, rep = render_card(c, ws.pack, with_report=True)
    assert not rep.warnings, rep.warnings
    return img


def px(img, x, y):
    p = img.pixelColor(x, y)
    return p.red(), p.green(), p.blue()


# coin hors du parchemin : la couleur de fond se voit
assert px(rendu(), 2, 2) == (0, 0, 0)
r = px(rendu(**{"fond_couleur.peinture": {"type": "couleur", "couleur": "#ff0000"}}), 2, 2)
assert r == (255, 0, 0), r
# la couleur du bandeau suit le type
for t, col in (("soins", (154, 186, 106)), ("attaque", (231, 57, 37)), ("defense", (91, 179, 249)), ("special", (255, 255, 255))):
    assert px(rendu(**{"type.choix": t}), 140, 1160) == col, t
# texte libre : couleur neutre
assert px(rendu(**{"type.choix": "libre", "type.libre": "RITUEL"}), 140, 1160) == (217, 217, 217)
# dégradé de fond (régression : rectangle sans arrondi rendu en couleur unie)
dg = {"type": "degrade", "nom": "x", "stops": [{"pos": 0.0, "couleur": "#ff0000"}, {"pos": 1.0, "couleur": "#0000ff"}]}
im = rendu(**{"fond_couleur.peinture": dg})
assert px(im, 16, 22)[0] > 200 and px(im, 16, 1205)[2] > 200 and px(im, 2, 2)[0] > 200 and px(im, 2, 1227)[2] > 200, (px(im, 16, 22), px(im, 16, 1205), px(im, 2, 2))
im = rendu(**{"fond_couleur.peinture": dg, "fond_couleur.sens": "horizontal"})
assert px(im, 16, 600)[0] > 200 and px(im, 763, 600)[2] > 200
# éléments du type : positions de départ dans le style (sinon ils ne sont pas déplaçables), y = 1135 pour le bandeau et son texte
c = ws.new_card("pouvoir_parchemin")
for k, z in (("type_ligne_haut", "rect"), ("type_ligne_bas", "rect"), ("type_bandeau", "rect"), ("type_texte", "zone")):
    assert ws.val(c, f"{k}.{z}") if hasattr(ws, "val") else c["valeurs"].get(f"{k}.{z}"), k
assert c["valeurs"]["type_bandeau.rect"][1] == 1135 and c["valeurs"]["type_texte.zone"][1] == 1135
print("OK test_pouvoir_type")
