"""Pastille de niveau des sorts (pack Warhammer) : niveau dynamique de 1 à 99, case « n+ », chiffre qui rapetisse pour rester dans le disque,
cartes enregistrées avec l'ancienne clé `niveau.choix`, pas d'éléments propres aux trésors sur les sorts."""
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


def carte(**v):
    c = ws.new_card("pouvoir_parchemin")
    c["valeurs"].pop("niveau.choix", None)
    c["valeurs"].update({"titre.texte": "BOULE DE FEU", **v})
    return c


def rendu(c):
    img, rep = render_card(c, ws.pack, with_report=True)
    assert not rep.warnings, rep.warnings
    return img


def blancs(img):
    """Cadre englobant des pixels blancs dans la pastille (zone de la carte entourant le disque)."""
    xs, ys = [], []
    for y in range(60, 220):
        for x in range(60, 240):
            c = img.pixelColor(x, y)
            if c.red() > 235 and c.green() > 235 and c.blue() > 235:
                xs.append(x); ys.append(y)
    return (min(xs), max(xs), min(ys), max(ys)) if xs else None


def octets(img):
    return bytes(img.constBits())[: img.sizeInBytes()]


ref = rendu(carte(**{"niveau.niveau": 4}))
assert octets(rendu(carte(**{"niveau.niveau": 4, "niveau.plus": False}))) == octets(ref)
plus = rendu(carte(**{"niveau.niveau": 4, "niveau.plus": True}))
assert octets(plus) != octets(ref)
bp, br = blancs(plus), blancs(ref)
assert bp[1] - bp[0] > br[1] - br[0] + 20, (bp, br)                              # le « + » élargit le texte
# tous les niveaux se dessinent, le texte reste dans le disque et centré en hauteur comme le chiffre « 1 » (un « 15+ » ne déborde pas, ne descend pas)
b1 = blancs(rendu(carte(**{"niveau.niveau": 1})))
cy1, cx1 = (b1[2] + b1[3]) / 2, (b1[0] + b1[1]) / 2
for niv, p in ((1, False), (4, True), (9, True), (12, False), (13, True), (15, True), (42, False), (99, True)):
    b = blancs(rendu(carte(**{"niveau.niveau": niv, "niveau.plus": p})))
    assert b and b[1] - b[0] <= 100 and abs((b[2] + b[3]) / 2 - cy1) <= 4 and abs((b[0] + b[1]) / 2 - cx1) <= 6, (niv, p, b, b1)
# au-delà de 99 : plafonné ; sous 1 : relevé
assert octets(rendu(carte(**{"niveau.niveau": 250}))) == octets(rendu(carte(**{"niveau.niveau": 99})))
assert octets(rendu(carte(**{"niveau.niveau": 0}))) == octets(rendu(carte(**{"niveau.niveau": 1})))
# carte enregistrée avec l'ancienne clé (liste de 12 médaillons) : le niveau est conservé
anc = carte(); anc["valeurs"].pop("niveau.niveau", None); anc["valeurs"]["niveau.choix"] = 7
assert octets(rendu(anc)) == octets(rendu(carte(**{"niveau.niveau": 7})))
# pas d'éléments propres aux trésors sur les sorts (texte du haut et du bas, pastille d'or, restriction de classe)
assert not {"haut", "bas", "pastille", "restriction", "bordures"} & set(ws.pack.types["pouvoir"]["graphe"]), list(ws.pack.types["pouvoir"]["graphe"])
# le bestiaire garde sa pastille colorée d'origine (niveau 1 à 10, sans « + »)
bc = ws.new_card("bestiaire_parchemin")
bc["valeurs"]["niveau.niveau"] = 9
assert render_card(bc, ws.pack).width() == 780
print("OK")
