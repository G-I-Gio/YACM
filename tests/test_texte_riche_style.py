"""Texte riche : couleur, dégradé et contour (recette « Texte riche »), contour de la pastille, dégradé des listes de blocs. Sans réglage : rendu inchangé."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import render_card
from yacm_engine.styles import new_card, type_of_style

ws = Workspace(user=Path(tempfile.mkdtemp()))
nid = ws.dupliquer_type("equipement", "Essai riche")
iid = ws.ajouter_element(nid, "texte_riche", {"nom": "Notes"})
sid = next(i for i, s in ws.pack.styles.items() if type_of_style(ws.pack, s) == nid)
TEXTE = "<b>Un texte assez long pour couler sur plusieurs lignes</b> et remplir la zone, avec des mots variés et un peu de longueur ici et là. " * 3


def rendre(**valeurs):
    c = new_card(ws.pack, sid)
    c["valeurs"][f"{iid}.texte"] = TEXTE
    c["valeurs"].update({f"{iid}.{k}": v for k, v in valeurs.items()})
    return render_card(c, ws.pack, with_report=True)[0]


def compte(img, test, y0=0, y1=None):
    n = 0
    for y in range(y0, min(img.height(), y1 or img.height())):
        for x in range(0, img.width(), 2):
            if test(QColor(img.pixel(x, y))):
                n += 1
    return n


rouge = lambda c: c.red() > 200 and c.green() < 60 and c.blue() < 60
vert = lambda c: c.green() > 200 and c.red() < 60 and c.blue() < 60
bleu = lambda c: c.blue() > 200 and c.red() < 60 and c.green() < 60

base = rendre()
assert compte(base, rouge) == 0 and compte(base, vert) == 0
assert rendre(contour=None) == base and rendre(peinture={"type": "couleur", "couleur": "#000000"}) == base, "sans réglage, le rendu est celui d'avant"

# couleur unie
r = rendre(peinture={"type": "couleur", "couleur": "#ff0000"})
assert compte(r, rouge) > 500

# contour : un liseré vert autour des lettres, les lettres gardent leur couleur
c = rendre(peinture={"type": "couleur", "couleur": "#ff0000"}, contour={"ep": 3, "peinture": {"type": "couleur", "couleur": "#00ff00"}})
assert compte(c, vert) > 200 and compte(c, rouge) > 200
# contour seul (texte noir par défaut)
assert compte(rendre(contour={"ep": 3, "peinture": {"type": "couleur", "couleur": "#00ff00"}}), vert) > 200
# épaisseur nulle : pas de contour
assert compte(rendre(contour={"ep": 0, "peinture": {"type": "couleur", "couleur": "#00ff00"}}), vert) == 0

# dégradé : rouge en haut de la zone, bleu en bas
g = rendre(peinture={"type": "degrade", "stops": [{"pos": 0, "couleur": "#ff0000"}, {"pos": 1, "couleur": "#0000ff"}]})
h = g.height()
assert compte(g, rouge, 0, h // 2) > 0 and compte(g, bleu, h // 2, h) > 0
assert compte(g, rouge, h // 2, h) < compte(g, rouge, 0, h // 2) and compte(g, bleu, 0, h // 2) < compte(g, bleu, h // 2, h)

# pastille : contour des chiffres (nouveau réglage exposé par la recette)
pid = ws.ajouter_element(nid, "pastille", {"nom": "Rang"})
assert "contour" in {x["cle"] for i in __import__("yacm_engine.uimodel", fromlist=["x"]).instances(ws.pack, nid, tout=True) if i["id"] == pid for x in i["styles"]}


def rendre_pastille(**v):
    c = new_card(ws.pack, sid)
    c["valeurs"][f"{pid}.valeur"] = "88"
    c["valeurs"][f"{pid}.taille_max"] = 90
    c["valeurs"].update({f"{pid}.{k}": x for k, x in v.items()})
    return render_card(c, ws.pack, with_report=True)[0]


assert compte(rendre_pastille(), vert) == 0
assert compte(rendre_pastille(contour={"ep": 3, "peinture": {"type": "couleur", "couleur": "#00ff00"}}), vert) > 50

# liste de blocs : un dégradé de l'onglet Style colore tout le texte (avant : sa première couleur seulement)
desc = ws.ajouter_element(nid, "liste_descriptions", {"nom": "Descriptions"})
modele = next(iter(ws.pack.types[nid]["graphe"][desc]["entrees"]["modeles"]))


def rendre_blocs(**v):
    c = new_card(ws.pack, sid)
    c["valeurs"][f"{desc}.blocs"] = [{"id": "d1", "modele": modele, "actif": True, "valeurs": {"texte": "Un long texte de description " * 12}}]
    c["valeurs"].update({f"{desc}.{k}": x for k, x in v.items()})
    return render_card(c, ws.pack, with_report=True)[0]


bg = rendre_blocs(peinture={"type": "degrade", "stops": [{"pos": 0, "couleur": "#ff0000"}, {"pos": 1, "couleur": "#0000ff"}]})
assert compte(bg, rouge) > 0 and compte(bg, bleu) > 0, "le dégradé doit avoir ses deux couleurs"
bc = rendre_blocs(peinture={"type": "couleur", "couleur": "#ff0000"})
assert compte(bc, rouge) > 0 and compte(bc, bleu) == 0
print("OK test_texte_riche_style")
