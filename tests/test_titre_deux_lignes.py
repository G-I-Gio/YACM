"""Titre des fiches : retour forcé (Entrée), coupure automatique sur deux lignes, seuil réglable (pack > style > carte)."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine import Pack, render_card
from yacm_engine.styles import new_card

pack = Pack(ROOT / "PACKS" / "warhammer_quest")
assert pack.defauts["deux_lignes_auto"] is True and pack.defauts["gain_deux_lignes"] == 1.15
LONG = "1 MAÎTRE NÉCROMANCIEN & 2D6 SQUELETTES"


def taille(style, texte=LONG, **v):
    c = new_card(pack, style)
    c["valeurs"]["titre.texte"] = texte
    c["valeurs"].update(v)
    _, rep = render_card(c, pack, with_report=True)
    return rep.sizes["titre"]


for style in ("bestiaire_parchemin", "monstre_parchemin", "tresor_classique", "equipement_achete"):
    seul = taille(style, **{"titre.deux_lignes_auto": False})
    auto = taille(style)
    forc = taille(style, texte="1 MAÎTRE NÉCROMANCIEN\n& 2D6 SQUELETTES")
    assert auto > seul * 1.15, (style, seul, auto)                               # la coupure automatique grossit la police
    assert abs(auto - forc) < 2, (style, auto, forc)                              # même rendu qu'un retour forcé au bon endroit
    assert taille(style, **{"titre.gain_deux_lignes": 3.0}) == seul               # seuil trop haut : pas de coupure
    assert taille(style, texte="FLÉAU") == taille(style, texte="FLÉAU", **{"titre.deux_lignes_auto": False})   # titre court : inchangé
# couche carte > pack : le défaut du pack est lu à chaque rendu (rien n'est figé dans la carte)
c = new_card(pack, "bestiaire_parchemin")
assert "titre.gain_deux_lignes" not in c["valeurs"] or c["valeurs"]["titre.gain_deux_lignes"] == 1.15
pack.manifest["defauts"]["gain_deux_lignes"] = 3.0
try:
    t3 = taille("bestiaire_parchemin")
finally:
    pack.manifest["defauts"]["gain_deux_lignes"] = 1.15
assert t3 == taille("bestiaire_parchemin", **{"titre.deux_lignes_auto": False}) or t3 < taille("bestiaire_parchemin")
print("ok titre deux lignes")
