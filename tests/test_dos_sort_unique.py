"""Dos de sort unique : famille à 5 options (mêmes couleurs que le recto des pouvoirs), couleurs personnalisées (une pour tous ou une par texte), image de fond optionnelle (pleine carte ou libre), champs masqués selon le choix."""
import json
import os
import sys
import tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine.pack import Pack
from yacm_engine import styles as sty
from yacm_engine.graph import render_card

pk = Pack(ROOT / "PACKS" / "warhammer_quest")
assert not pk.errors, pk.errors
t = pk.types["dos_sort"]
assert pk.styles["dos_sort"]["type"] == "dos_sort" and pk.styles["dos_sort"]["groupe"] == "Dos de carte"
assert [o["valeur"] for o in t["graphe"]["famille"]["entrees"]["options"]] == ["attaque", "defense", "soins", "special", "perso"]

# mêmes couleurs que le recto des pouvoirs
recto = json.loads((ROOT / "PACKS" / "warhammer_quest" / "types" / "pouvoir.json").read_text(encoding="utf-8"))["graphe"]["type_couleur"]["entrees"]["cas"]
for fam, peinture in recto.items():
    assert t["graphe"]["fin_titre"]["entrees"]["cas"][fam] == peinture, fam


def rendu(**v):
    c = sty.new_card(pk, "dos_sort")
    c["valeurs"].update(v)
    img = render_card(c, pk)
    assert (img.width(), img.height()) == (780, 1230)
    return img


def encre(img, rgb, y0, y1, tol=30):
    n = 0
    for y in range(y0, y1, 3):
        for x in range(60, 708, 3):
            p = img.pixelColor(x, y)
            n += abs(p.red() - rgb[0]) < tol and abs(p.green() - rgb[1]) < tol and abs(p.blue() - rgb[2]) < tol
    return n


HAUT, BAS = (95, 290), (940, 1120)
for fam, rgb in (("soins", (154, 186, 106)), ("attaque", (231, 57, 37)), ("defense", (91, 179, 249)), ("special", (255, 255, 255))):
    img = rendu(**{"famille.choix": fam})
    assert encre(img, rgb, *HAUT) > 40 and encre(img, rgb, *BAS) > 40, fam
# personnalisé : une couleur pour les trois textes
V = {"type": "couleur", "couleur": "#ff00ff"}
img = rendu(**{"famille.choix": "perso", "c_commune.peinture": V})
assert encre(img, (255, 0, 255), *HAUT) > 40 and encre(img, (255, 0, 255), *BAS) > 40
# une couleur par texte : titre et texte du bas distincts
img = rendu(**{"famille.choix": "perso", "mode_couleur.choix": "separees", "c_titre.peinture": V,
               "c_bas.peinture": {"type": "couleur", "couleur": "#00ff00"}, "c_commune.peinture": {"type": "couleur", "couleur": "#ff0000"}})
assert encre(img, (255, 0, 255), *HAUT) > 40 and encre(img, (0, 255, 0), *BAS) > 40
assert encre(img, (255, 0, 0), *HAUT) == 0 and encre(img, (255, 0, 255), *BAS) == 0
# couleur de fond
rouge = {"type": "couleur", "couleur": "#800000"}
assert rendu(**{"fond.fond": rouge}).pixelColor(30, 600).red() > 100
# image de fond : aucune (rien), pleine carte (étirée), libre (dans sa zone)
base = rendu()
IMG = "ILLUSTRATIONS/roue_sorts.png"
assert base.pixelColor(30, 600).getRgb() == (0, 0, 0, 255)
plein = rendu(**{"image_arriere.choix": "perso", "image_arriere.perso": IMG})
libre = rendu(**{"image_arriere.choix": "perso", "image_arriere.perso": IMG, "image_placement.choix": "libre", "image_arriere.zone": [20, 20, 200, 200]})
assert plein.pixelColor(30, 600) != base.pixelColor(30, 600) or plein.pixelColor(60, 400) != base.pixelColor(60, 400)
assert libre.pixelColor(100, 120) != base.pixelColor(100, 120) and libre.pixelColor(700, 700) == base.pixelColor(700, 700)

# interface : champs masqués selon le choix
from yacm_app import ui
from yacm_app.workspace import Workspace
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "c")
w = ui.MainWindow(ws)
w.show()
w.action_new("dos_sort")


def visibles():
    return {f"{f.ctx.id}.{f.ctx.spec.get('cle')}": f.visible for f in w.panels.fws if f.ctx.id in ("mode_couleur", "c_commune", "c_haut", "c_titre", "c_bas", "image_placement", "image_arriere", "famille")}


def poser(adresse, valeur):
    w.card["valeurs"][adresse] = valeur
    w._loading = True
    w.panels.load(w.card)
    w._loading = False


v = visibles()
assert v["famille.choix"] and not v["mode_couleur.choix"] and not v["c_commune.peinture"] and not v["c_titre.peinture"] and not v["image_placement.choix"], v
poser("famille.choix", "perso")
v = visibles()
assert v["mode_couleur.choix"] and v["c_commune.peinture"] and not v["c_titre.peinture"], v
poser("mode_couleur.choix", "separees")
v = visibles()
assert not v["c_commune.peinture"] and v["c_haut.peinture"] and v["c_titre.peinture"] and v["c_bas.peinture"], v
poser("image_arriere.choix", "perso")
assert visibles()["image_placement.choix"]
poser("famille.choix", "soins")
v = visibles()
assert not v["mode_couleur.choix"] and not v["c_titre.peinture"], v
print("OK test_dos_sort_unique")

# vraie interaction : changer le combo « Famille » fait apparaître / disparaître les champs sans recharger la carte
from PySide6.QtWidgets import QComboBox
w.action_new("dos_sort")
fw = {(f.ctx.id, f.ctx.spec.get("cle")): f for f in w.panels.fws}
combo = fw[("famille", "choix")].widget.findChild(QComboBox)
combo.setCurrentIndex(combo.findData("perso"))
assert fw[("mode_couleur", "choix")].visible and fw[("c_commune", "peinture")].visible and not fw[("c_titre", "peinture")].visible
combo.setCurrentIndex(combo.findData("soins"))
assert not fw[("mode_couleur", "choix")].visible and not fw[("c_commune", "peinture")].visible
cimg = fw[("image_arriere", "choix")].widget.findChild(QComboBox)
cimg.setCurrentIndex(cimg.findData("perso"))
assert fw[("image_placement", "choix")].visible and fw[("image_arriere", "perso")].visible, "image perso"
print("OK interaction")

# champ lié grisé : il montre la couleur réellement utilisée, y compris après un changement de famille
from yacm_app.widgets_peinture import PeintureButton
w.dirty = False
w.action_new("dos_sort")
fw = {(f.ctx.id, f.ctx.spec.get("cle")): f for f in w.panels.fws}
combo = fw[("famille", "choix")].widget.findChild(QComboBox)
couleur = lambda: fw[("titre", "peinture")].widget.findChild(PeintureButton).value["couleur"]
combo.setCurrentIndex(combo.findData("attaque"))
assert couleur().lower() == "#e73925" and not fw[("titre", "peinture")].widget.isEnabled(), couleur()
combo.setCurrentIndex(combo.findData("defense"))
assert couleur().lower() == "#5bb3f9", couleur()
# image de fond libre : sa zone est dans la carte (déplaçable) ; la couleur de fond n'offre plus d'image (elle est derrière l'image)
assert w.card["valeurs"].get("image_arriere.zone") == [0, 0, 780, 1230]
assert t["graphe"]["fond"]["entrees"]["couleur_seule"] is True
img = rendu(**{"fond.fond": {"type": "image", "fichier": "FONDS/parchemin_pouvoir.png"}})
assert img.pixelColor(30, 600).getRgb()[:3] == (203, 191, 159), "avec couleur_seule, un fond « image » est ignoré"
print("OK champ lié + fond")

# deux lignes avec contour : le pas des lignes tient compte de l'épaisseur du contour (le contour d'une ligne ne recouvre plus l'encre de l'autre)
from yacm_engine import draw as D
_, _, _ = D._build_block(["SORT", "DU CUL"], "Caslon Antique", 100, False, False, ("auto", 0.14))
a = D._build_block(["SORT", "DU CUL"], "Caslon Antique", 100, False, False, ("auto", 0.14))[0]
b = D._build_block(["SORT", "DU CUL"], "Caslon Antique", 100, False, False, ("auto", 0.14, 10))[0]
assert abs((b[1][1] - b[0][1]) - (a[1][1] - a[0][1]) - 10) < 1e-6
print("OK interligne avec contour")

# les deux textes ont la même taille (case « même taille », cochée par défaut) ; décochée, chacun s'ajuste seul
c = sty.new_card(pk, "dos_sort")
c["valeurs"].update({"titre.texte": "SORT DU CUL", "sous_titre.texte": "SORT DU CUL"})
assert c["valeurs"]["sous_titre.meme_taille"] is True
s = render_card(c, pk, with_report=True)[1].sizes
assert s["titre"] == s["sous_titre"], s
c["valeurs"]["sous_titre.meme_taille"] = False
s = render_card(c, pk, with_report=True)[1].sizes
assert s["titre"] != s["sous_titre"], s
print("OK même taille")
