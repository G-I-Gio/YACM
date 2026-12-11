"""Marge : arrondi des coins du dessin (`rayon`, px de la carte). Il s'hérite comme la marge (pack › type › style › carte), ne change que les coins
(bords droits identiques au pixel près, aperçu inchangé), est borné par la taille du dessin et sans effet sans marge."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine.pack import Pack
from yacm_engine import styles as sty
from yacm_engine.graph import render_card, marge_heritee, marge_du_style, _marge_valide

pk = Pack(ROOT / "PACKS" / "warhammer_quest")
assert not pk.errors, pk.errors

# 1. réglage valide : `rayon` est un nombre ≥ 0 (booléens, négatifs et textes ignorés)
assert _marge_valide({"px": 10, "rayon": 12}) == {"px": 10.0, "rayon": 12.0}
assert _marge_valide({"px": 10, "rayon": -1}) == {"px": 10.0} and _marge_valide({"rayon": True}) == {} and _marge_valide({"rayon": "9"}) == {}

# 2. héritage : coins droits par défaut ; un niveau ne remplace que ce qu'il donne ; la carte peut redresser les coins
c = sty.new_card(pk, "evenement_simple")
assert marge_heritee(c, pk, "carte")["rayon"] == 0.0
pk.manifest["defauts"]["marge"] = {"px": 10, "couleur": "auto", "rayon": 30}
assert marge_heritee(c, pk, "carte") == {"px": 10.0, "couleur": "auto", "rayon": 30.0}
c["marge"] = {"px": 20}
assert marge_heritee(c, pk, "carte") == {"px": 20.0, "couleur": "auto", "rayon": 30.0}, "la carte ne dit rien du rayon : il reste hérité"
c["marge"] = {"px": 20, "rayon": 0}
assert marge_heritee(c, pk, "carte")["rayon"] == 0.0
pk.manifest["defauts"]["marge"] = {"px": 10, "couleur": "auto"}

# 3. rendu : couleur du cadre choisie. Le dessin est réduit d'un même facteur sur les deux axes : posé en (10, 16), il mesure 760 × 1198 px.
def rendre(rayon, scale=1.0, px=10):
    c = sty.new_card(pk, "evenement_simple")
    c["marge"] = {"px": px, "couleur": "#ff00ff", **({"rayon": rayon} if rayon is not None else {})}
    return render_card(c, pk, scale=scale, with_report=True)

droit, rep0 = rendre(None)
rond, rep1 = rendre(40)
assert (rond.width(), rond.height()) == (780, 1230) and rep1.marge == rep0.marge, "taille et aperçu inchangés"
cadre = "#ff00ff"
assert droit.pixelColor(10, 16).name() != cadre, "sans arrondi, le coin du dessin touche le cadre"
for xy in ((10, 16), (11, 17), (14, 20), (769, 16), (10, 1213), (769, 1213)):        # le coin extrême est rendu au cadre, aux quatre coins
    assert rond.pixelColor(*xy).name() == cadre, xy
assert rond.pixelColor(30, 36).name() == droit.pixelColor(30, 36).name(), "à l'intérieur de l'arrondi, le dessin est intact"
# bords droits : mêmes pixels, hors des 40 px de chaque coin
bord = [(x, y) for y in (16, 17, 614, 1212, 1213) for x in range(60, 720, 7)] + [(x, y) for x in (10, 11, 388, 768, 769) for y in range(70, 1160, 11)]
assert all(rond.pixelColor(*p) == droit.pixelColor(*p) for p in bord), "seuls les coins changent"
# le rayon se mesure sur la carte : la demi-échelle donne le même dessin, réduit
moitie, demi_droit = rendre(40, 0.5)[0], rendre(None, 0.5)[0]
assert (moitie.width(), moitie.height()) == (390, 615) and moitie.pixelColor(5, 8).name() == cadre and moitie.pixelColor(15, 18) == demi_droit.pixelColor(15, 18) and demi_droit.pixelColor(5, 8).name() != cadre

# 4. borne : un rayon énorme ne casse rien (le dessin devient une capsule/ellipse), les 4 coins restent au cadre
enorme = rendre(100000)[0]
assert enorme.pixelColor(10, 16).name() == cadre and enorme.pixelColor(390, 615).name() == droit.pixelColor(390, 615).name()

# 5. sans marge, pas d'arrondi (coins du dessin = coins de la carte) et le rendu ne change pas
sans, rep = rendre(40, px=0)
assert rep.marge is None and sans == rendre(None, px=0)[0]
c = sty.new_card(pk, "evenement_simple"); c["marge"] = {"px": 0, "rayon": 40}
assert marge_du_style(c, pk, 780, 1230) is None

# 6. un style qui arrondit : la carte l'hérite, et « enregistrer comme style » garde le rayon
c = sty.new_card(pk, "evenement_simple")
c["marge"] = {"px": 12, "couleur": "#112233", "rayon": 18}
assert sty.save_style(pk, c, "Arrondi", "test_marge_arrondie")["marge"] == {"px": 12.0, "couleur": "#112233", "rayon": 18.0}
print("OK test_marge_arrondie")
