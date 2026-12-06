"""Cartes « passage de niveau » (pack Warhammer Quest) : deux styles dans « Fiche de bestiaire », titre et ligne au choix ou libres,
niveau suivant calculé, illustration d'objet libre visible seulement dans la fenêtre arrondie."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine import render_card
from yacm_app.workspace import Workspace
from yacm_app import ui

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp); ws.create_project("p"); ws.open_project("p")
assert not ws.pack.errors, ws.pack.errors
assert ws.styles["passage_niveau"]["type"] == "passage_niveau" and ws.styles["passage_relance"]["type"] == "passage_niveau"
assert set(ws.variants_of("passage_niveau")) == {"passage_niveau", "passage_relance"}

# 1. nœud texte_choix : niveau suivant borné, même niveau, libre, aucune ligne
from yacm_engine.noeuds.texte_choix import rendu as tc
class C:
    def __init__(s, **v): s.d = v
    def v(s, k): return s.d.get(k)
OPT = [{"valeur": "s", "texte": "N{n+1}"}, {"valeur": "m", "texte": "N{n}"}, {"valeur": "l", "libre": True}, {"valeur": "a", "texte": ""}]
f = lambda **k: tc.rendu(C(options=OPT, **k))["texte"]
assert f(choix="s", nombre=3, bornes=[1, 10]) == "N4" and f(choix="s", nombre=10, bornes=[1, 10]) == "N10"
assert f(choix="m", nombre=7) == "N7" and f(choix="a", nombre=2) == "" and f(choix="l", libre="à moi", nombre=2) == "à moi"
assert f(choix="inconnu", nombre=1) == "N2", "première option si le choix est inconnu"

# 2. rendu : le texte change avec le choix ; la pastille garde sa couleur par niveau
def carte(style, **v):
    c = ws.new_card(style); c["valeurs"].update(v); return c
def octets(img): return bytes(img.constBits())
base = render_card(carte("passage_niveau", **{"niveau.niveau": 3}), ws.pack)
assert base.width() == 780 and base.height() == 1230
assert octets(render_card(carte("passage_niveau", **{"niveau.niveau": 4}), ws.pack)) != octets(base), "niveau suivant : le texte et la pastille changent"
assert octets(render_card(carte("passage_niveau", **{"niveau.niveau": 3, "ligne_sel.choix": "meme"}), ws.pack)) != octets(base)
assert octets(render_card(carte("passage_niveau", **{"niveau.niveau": 3, "ligne_sel.choix": "aucune"}), ws.pack)) != octets(base)
libre = render_card(carte("passage_niveau", **{"niveau.niveau": 3, "titre_sel.choix": "libre", "titre_sel.libre": "MON TITRE"}), ws.pack)
assert octets(libre) != octets(base)
rel = carte("passage_relance")
assert rel["valeurs"]["titre_sel.choix"] == "relance" and rel["valeurs"]["ligne_sel.choix"] == "aucune"
assert ws.card_title(carte("passage_niveau", **{"titre_sel.libre": "ABC"})) == "ABC"

# 3. illustration : un objet libre sous le cadre n'est visible que dans la fenêtre arrondie ; le haut de carte reste noir
c = carte("passage_relance", **{"niveau.niveau": 10})
im = ws.make_image_object(c, "ILLUSTRATIONS/amulette_crane.png")
im.update({"x": 390, "y": 615, "echelle": 3.0, "dessus": False}); c["objets"] = [im]
img = render_card(c, ws.pack)
def clair(x, y): p = img.pixelColor(x, y); return p.red() + p.green() + p.blue() > 60
assert sum(clair(x, y) for x in range(150, 620, 8) for y in range(300, 1000, 8)) > 50, "l'illustration est visible dans la fenêtre"
assert not any(clair(x, y) for x in range(110, 650, 4) for y in range(110, 134, 4)), "rien sous le titre, au-dessus de la fenêtre"
assert img.pixelColor(2, 140).red() < 40, "coin arrondi de la fenêtre : noir"
assert not any(clair(x, y) for y in range(300, 1000, 8) for x in (2, 6)) and not any(clair(x, y) for x in range(100, 650, 8) for y in (1226, 1229)), "marge noire autour de la fenêtre"

# 4. menu « Nouvelle carte » : les deux styles sont rangés sous « Fiche de bestiaire »
w = ui.MainWindow(ws); w.show(); w._fill_new_menu()
sous = next(a.menu() for a in w.new_menu.actions() if a.text() == "Fiche de bestiaire")
noms = [a.text() for a in sous.actions()]
assert "Passage de niveau" in noms and "Relancer sur le même niveau" in noms and "Parchemin" in noms, noms
assert not any(a.text().startswith("Passage de niveau") for a in w.new_menu.actions()), "pas d'entrée à part"
# nouvelle carte depuis le menu : les contenus s'affichent (liste de titre, texte libre, ligne, niveau)
w.action_new("passage_relance")
from PySide6.QtWidgets import QComboBox
combos = {c.currentText() for c in w.findChildren(QComboBox)}
assert {"Relancez sur cette table", "Aucune ligne"} <= combos, combos      # titre et ligne choisis par le style, modifiables dans la carte
cb = next(c for c in w.findChildren(QComboBox) if c.currentText() == "Aucune ligne")
cb.setCurrentIndex(cb.findData("meme"))
assert w.card["valeurs"]["ligne_sel.choix"] == "meme"
print("OK", noms)
