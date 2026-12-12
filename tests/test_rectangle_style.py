"""Rectangle : angles arrondis, bordure, opacité, sens du dégradé. Sans réglage, le rendu est celui d'un rectangle plein, comme avant.
Le dessin est vérifié sur une image à part (positions exactes), puis dans une vraie carte (la recette transmet bien les réglages)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import render_card
from yacm_engine.formes import dessiner_rect
from yacm_engine.styles import new_card, type_of_style

ROUGE = {"type": "couleur", "couleur": "#ff0000"}
VERT = {"type": "couleur", "couleur": "#00ff00"}
DEG = {"type": "degrade", "stops": [{"pos": 0, "couleur": "#ff0000"}, {"pos": 1, "couleur": "#0000ff"}]}
X, Y, W, H = 20, 20, 200, 120


def rouge(c): return c.red() > 200 and c.green() < 60 and c.blue() < 60
def bleu(c): return c.blue() > 200 and c.red() < 60 and c.green() < 60
def vert(c): return c.green() > 200 and c.red() < 60 and c.blue() < 60


def dessiner(peinture, opacite=1.0, **kw):
    img = QImage(240, 160, QImage.Format_ARGB32)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    p.setOpacity(opacite)
    dessiner_rect(p, (X, Y, W, H), peinture, **kw)
    p.end()
    return img


def px(img, x, y):
    return QColor(img.pixel(int(x), int(y)))


# plein, sans réglage : identique au rectangle plein d'avant (même image avec les valeurs par défaut)
base = dessiner(ROUGE)
assert rouge(px(base, X + 1, Y + 1)) and rouge(px(base, X + W - 2, Y + H - 2)) and px(base, X - 2, Y).getRgb() == (255, 255, 255, 255)
assert dessiner(ROUGE, rayon=0, sens="vertical", bordure=None) == base

# arrondi : le coin est vide, le centre et le milieu des côtés restent pleins ; borné à la moitié du côté
r = dessiner(ROUGE, rayon=40)
assert not rouge(px(r, X + 2, Y + 2)) and not rouge(px(r, X + W - 3, Y + H - 3))
assert rouge(px(r, X + W / 2, Y + H / 2)) and rouge(px(r, X + W / 2, Y + 1)) and rouge(px(r, X + 1, Y + H / 2))
assert rouge(px(dessiner(ROUGE, rayon=9999), X + W / 2, Y + H / 2))
assert dessiner(ROUGE, rayon="abc") == base and dessiner(ROUGE, rayon=-5) == base

# bordure : liseré vert à l'intérieur du bord, centre inchangé, taille du rectangle inchangée
b = dessiner(ROUGE, bordure={"ep": 8, "peinture": VERT})
assert vert(px(b, X + 3, Y + H / 2)) and vert(px(b, X + W / 2, Y + 3)) and rouge(px(b, X + W / 2, Y + H / 2))
assert not vert(px(b, X + 12, Y + H / 2)) and px(b, X - 2, Y + H / 2).getRgb() == (255, 255, 255, 255)
assert rouge(px(dessiner(ROUGE, bordure={"ep": 8, "peinture": {"type": "texte"}}), X + 3, Y + H / 2))        # « comme le remplissage »
ba = dessiner(ROUGE, rayon=30, bordure={"ep": 6, "peinture": VERT})
assert not vert(px(ba, X + 1, Y + 1)) and vert(px(ba, X + W / 2, Y + 2))
for ep in (0, -3, 9999, "x", None):                                                  # épaisseur absurde : pas d'erreur
    dessiner(ROUGE, bordure={"ep": ep, "peinture": ROUGE})
assert dessiner(ROUGE, bordure={"ep": 0, "peinture": VERT}) == base

# opacité : le rectangle est demi-transparent sur le fond blanc
c = px(dessiner(ROUGE, opacite=0.5), X + W / 2, Y + H / 2)
assert c.red() > 240 and 100 < c.green() < 160, c.getRgb()

# sens du dégradé
v = dessiner(DEG)                                                                      # de haut en bas, comme avant
assert rouge(px(v, X + W / 2, Y + 2)) and bleu(px(v, X + W / 2, Y + H - 3))
assert dessiner(DEG, sens="vertical") == v and dessiner(DEG, sens="inconnu") == v
hz = dessiner(DEG, sens="horizontal")
assert rouge(px(hz, X + 2, Y + H / 2)) and bleu(px(hz, X + W - 3, Y + H / 2))
assert abs(px(hz, X + W / 2, Y + 4).red() - px(hz, X + W / 2, Y + H - 5).red()) < 8
dg = dessiner(DEG, sens="diagonale")
assert px(dg, X + 3, Y + 3).red() > 200 and px(dg, X + W - 4, Y + H - 4).blue() > 200
m = px(dg, X + W - 4, Y + 3)
assert 40 < m.red() < 215 and 40 < m.blue() < 215, m.getRgb()                  # le coin haut-droit est au milieu du dégradé

# dans une vraie carte : la recette transmet les réglages (le rendu change, sans réglage il est celui d'avant)
ws = Workspace(user=Path(tempfile.mkdtemp()))
nid = ws.dupliquer_type("equipement", "Essai rectangle")
iid = ws.ajouter_element(nid, "rectangle", {"nom": "Panneau"})
sid = next(i for i, s in ws.pack.styles.items() if type_of_style(ws.pack, s) == nid)


def carte(**v):
    c = new_card(ws.pack, sid)
    c["valeurs"][f"{iid}.rect"] = [300, 300, 200, 120]
    c["valeurs"][f"{iid}.peinture"] = ROUGE
    c["valeurs"].update({f"{iid}.{k}": x for k, x in v.items()})
    return render_card(c, ws.pack, with_report=True)[0]


def nb(img, test):
    return sum(1 for y in range(280, 460) for x in range(280, 520) if test(px(img, x, y)))


carte()
ref = carte()
assert carte(rayon=0, sens="vertical", opacite=1.0, bordure=None) == ref
assert nb(carte(rayon=60), rouge) < nb(ref, rouge) - 500                                # angles arrondis : moins de rouge
assert nb(carte(bordure={"ep": 10, "peinture": VERT}), vert) > 800                      # bordure verte
assert nb(carte(opacite=0.4), rouge) < nb(ref, rouge) / 2                               # transparent : presque plus de rouge pur
assert nb(carte(peinture=DEG, sens="horizontal"), bleu) > 500                           # dégradé horizontal : du bleu sur la droite

# éditeur de type : les réglages du rectangle (et sa rotation) sont enregistrés dans le type, puis relus sur une carte neuve
from yacm_engine import types_perso as tp
modele = tp.carte_modele(ws.pack, sid)
BORD = {"ep": 8, "peinture": VERT}
modele["valeurs"].update({f"{iid}.rayon": 25, f"{iid}.opacite": 0.5, f"{iid}.sens": "horizontal", f"{iid}.bordure": BORD, f"{iid}.rotation": 15})
tp.enregistrer_modele(ws.pack, modele)
tp.fin_edition(ws.pack)
neuve = new_card(ws.pack, sid)["valeurs"]
assert neuve.get(f"{iid}.rayon") == 25 and neuve.get(f"{iid}.opacite") == 0.5 and neuve.get(f"{iid}.sens") == "horizontal", neuve
assert neuve.get(f"{iid}.bordure") == BORD and neuve.get(f"{iid}.rotation") == 15, neuve
print("OK test_rectangle_style")
