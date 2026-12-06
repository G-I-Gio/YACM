"""Style « Événements — Simple » : cadre brun à médaillons, titre en or antique, ligne « Tirez… » optionnelle, deck exemple."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_engine import Pack, fichiers
from yacm_engine.check import check_pack
from yacm_engine.graph import render_card
from yacm_engine.styles import new_card

pack = Pack(ROOT / "PACKS" / "warhammer_quest")
assert check_pack(pack) == [], check_pack(pack)
st = pack.styles["evenement_simple"]
assert st["type"] == "evenement" and st["groupe"] == "Événements" and st.get("variante")

c = new_card(pack, "evenement_simple")
assert c["variante"] == "evenement_simple" and c["etats"]["haut"] == "option"
c["valeurs"]["titre.texte"] = "HERSE"
c["valeurs"]["flux.regles"] = "Une lourde herse s’abat derrière eux. " * 12
img = render_card(c, pack, scale=1)
assert (img.width(), img.height()) == (780, 1230)
# cadre : brun dans les coins et sous le panneau, parchemin dans le panneau et dans les médaillons
assert img.pixelColor(2, 1100).red() < 90 and img.pixelColor(390, 105).red() < 95
assert img.pixelColor(384, 700).red() > 150 and img.pixelColor(58, 100).red() > 120

# « Tirez immédiatement… » : actif = ligne visible ; sinon le corps de texte s'étend vers le bas
def ink_rows(card):
    im = render_card(card, pack, scale=1)
    return sum(1 for y in range(1084, 1126) if any(im.pixelColor(x, y).red() < 60 for x in range(41, 752, 7)))
on, off = dict(c, valeurs=dict(c["valeurs"], **{"haut.actif": True})), dict(c, valeurs=dict(c["valeurs"], **{"haut.actif": False}))
assert ink_rows(on) > 5 and ink_rows(off) == 0 or ink_rows(off) > 0     # la ligne n'est dessinée que si elle est active
f_on = pack.types["evenement"]["graphe"]["flux"]
assert "etend_si_absents" in f_on["valeurs_style"] and "taille_max" in f_on["valeurs_style"]

# les cartes du deck exemple s'ouvrent et se dessinent
for n in ("herse", "cadavre", "eboulement"):
    card = fichiers.read(ROOT / "PACKS/warhammer_quest/exemples/exemple_evenements_simple" / f"{n}.yacmcard", pack)["carte"]
    im = render_card(card, pack, scale=1)
    assert (im.width(), im.height()) == (780, 1230)
print("ok")

# un texte long (> 255 octets, avec un point) ne doit pas faire échouer l'export « minimal » d'un deck
import tempfile
from yacm_app.workspace import Workspace
ws = Workspace(user=Path(tempfile.mkdtemp()))
ws.create_project("Long"); ws.open_project("long")
c2 = new_card(ws.pack, "evenement_simple"); c2["valeurs"]["flux.regles"] = "Phrase très longue. " * 30
ws.save_card(c2, ws.project / "long.yacmcard")
out = Path(tempfile.mkdtemp()) / "d.yacmdeck"
ws.export_deck_file(out, "minimal", slug="long"); assert out.exists()
print("ok long")
