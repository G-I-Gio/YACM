"""Images : opacité, teinte, miroir (recettes « Image fixe », « Liste d'images », « Image plein cadre ») et recette « Fond ».
Sans réglage, le rendu est celui d'avant ; les réglages sont enregistrés dans le type par l'éditeur."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import render_card, types_perso as tp
from yacm_engine.styles import new_card, type_of_style
from yacm_engine.teinte_image import dessiner_image

ROUGE = {"type": "couleur", "couleur": "#ff0000"}
VERT = {"type": "couleur", "couleur": "#00ff00"}


def rouge(c): return c.red() > 200 and c.green() < 60 and c.blue() < 60
def vert(c): return c.green() > 200 and c.red() < 60 and c.blue() < 60
def bleu(c): return c.blue() > 200 and c.red() < 60 and c.green() < 60
def px(img, x, y): return QColor(img.pixel(int(x), int(y)))


# image de test : moitié gauche rouge (dominante), en haut à droite vert, en bas à droite bleu
tmp = Path(tempfile.mkdtemp())
src = QImage(80, 40, QImage.Format_ARGB32)
src.fill(QColor("#ff0000"))
q = QPainter(src)
q.fillRect(40, 0, 40, 20, QColor("#00ff00")); q.fillRect(40, 20, 40, 20, QColor("#0000ff"))
q.end()
fichier = tmp / "quarts.png"
src.save(str(fichier))


def dessiner(**kw):
    img = QImage(100, 60, QImage.Format_ARGB32)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    dessiner_image(p, src, QRectF(10, 10, 80, 40), **kw)
    p.end()
    return img


base = dessiner()
assert rouge(px(base, 20, 20)) and vert(px(base, 80, 20)) and bleu(px(base, 80, 40))
assert dessiner(opacite=1.0, miroir="aucun", teinte=None) == base and dessiner(miroir="inconnu") == base and dessiner(opacite="x") == base

h = dessiner(miroir="horizontal")                                  # gauche ↔ droite
assert vert(px(h, 20, 20)) and bleu(px(h, 20, 40)) and rouge(px(h, 80, 20))
v = dessiner(miroir="vertical")                                    # haut ↔ bas
assert bleu(px(v, 80, 20)) and vert(px(v, 80, 40)) and rouge(px(v, 20, 20))
d = dessiner(miroir="les_deux")
assert bleu(px(d, 20, 20)) and vert(px(d, 20, 40)) and rouge(px(d, 80, 20))
assert px(h, 5, 5).getRgb() == (255, 255, 255, 255)                # le miroir reste dans le rectangle

c = px(dessiner(opacite=0.5), 20, 20)                              # rouge à moitié transparent sur blanc
assert c.red() > 240 and 100 < c.green() < 160, c.getRgb()
assert dessiner(opacite=0.0) == dessiner(opacite=0) and px(dessiner(opacite=0.0), 20, 20).getRgb() == (255, 255, 255, 255)

brun = QImage(80, 40, QImage.Format_ARGB32)                          # teinte : la couleur dominante (ici brune) devient la couleur choisie
brun.fill(QColor("#c86432"))
img = QImage(100, 60, QImage.Format_ARGB32); img.fill(QColor("#ffffff"))
p = QPainter(img); dessiner_image(p, brun, QRectF(10, 10, 80, 40), teinte=VERT); p.end()
t = px(img, 50, 30)
assert vert(t), t.getRgb()

# --- dans une vraie carte
ws = Workspace(user=tmp / "u")
nid = ws.dupliquer_type("equipement", "Essai images")
iid = ws.ajouter_element(nid, "image_fixe", {"nom": "Logo", "image": str(fichier)})
sid = next(i for i, s in ws.pack.styles.items() if type_of_style(ws.pack, s) == nid)
nid2 = ws.dupliquer_type("equipement", "Essai cadre")                    # le cadre couvre toute la carte : dans un autre type
cad = ws.ajouter_element(nid2, "image_plein_cadre", {"nom": "Cadre", "image": str(fichier)})
nid3 = ws.dupliquer_type("equipement", "Essai fond")
fon = ws.ajouter_element(nid3, "fond", {"nom": "Fond 2"})
sid2 = next(i for i, s in ws.pack.styles.items() if type_of_style(ws.pack, s) == nid2)


def carte(**v):
    c = new_card(ws.pack, sid)
    c["valeurs"][f"{iid}.zone"] = [300, 300, 160, 80]
    c["valeurs"].update({f"{iid}.{k}": x for k, x in v.items()})
    return render_card(c, ws.pack, with_report=True)[0]


carte()
ref = carte()
assert carte(opacite=1.0, miroir="aucun", teinte=None) == ref
assert px(ref, 320, 320).red() > 200 and px(ref, 320, 320).green() < 60
assert vert(px(carte(miroir="horizontal"), 320, 320))
assert px(carte(opacite=0.3), 320, 320).green() > 100
# recette « fond » et « image plein cadre » : les éléments existent et se rendent sans erreur
assert ws.pack.types[nid2]["graphe"][cad]["noeud"] == "image_plein_cadre" and ws.pack.types[nid3]["graphe"][fon]["noeud"] == "fond"
sid3 = next(i for i, s in ws.pack.styles.items() if type_of_style(ws.pack, s) == nid3)
c3 = new_card(ws.pack, sid3)
c3["valeurs"][f"{fon}.fond"] = {"type": "couleur", "couleur": "#00ff00"}
assert vert(px(render_card(c3, ws.pack, with_report=True)[0], 400, 600))                 # le fond ajouté recouvre la carte


def cadre(**v):
    c = new_card(ws.pack, sid2)
    c["valeurs"].update({f"{cad}.{k}": x for k, x in v.items()})
    return render_card(c, ws.pack, with_report=True)[0]


cadre()
r2 = cadre()
assert cadre(opacite=1.0, miroir="aucun", teinte=None) == r2 and cadre(miroir="horizontal") != r2 and cadre(opacite=0.3) != r2

# --- éditeur de type : les réglages sont enregistrés dans le type
for sd, ids, vals in ((sid, iid, {"opacite": 0.5, "miroir": "vertical", "teinte": VERT}), (sid2, cad, {"opacite": 0.4, "miroir": "horizontal"})):
    modele = tp.carte_modele(ws.pack, sd)
    modele["valeurs"].update({f"{ids}.{k}": x for k, x in vals.items()})
    tp.enregistrer_modele(ws.pack, modele)
    tp.fin_edition(ws.pack)
    neuve = new_card(ws.pack, sd)["valeurs"]
    assert all(neuve.get(f"{ids}.{k}") == x for k, x in vals.items()), neuve
print("OK test_image_retouche")
