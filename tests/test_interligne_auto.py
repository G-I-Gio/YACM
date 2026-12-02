"""Interligne auto des champs texte (texte_ajuste) : pas des lignes calculé sur l'encre, case et valeur manuelle."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import render_card, draw

ws = Workspace(user=Path(tempfile.mkdtemp()))
assert ws.pack.token("$defauts.interligne_auto") is True and abs(ws.pack.token("$defauts.espace_lignes") - 0.14) < 1e-9

# moteur : le pas augmente avec l'espace voulu ; entre les lignes l'espace d'encre vaut au moins e × capitales
fam = "Garamond"
lignes = ["UTILISABLE UNE FOIS", "PAR AVENTURE"]
def ecart(e, px=80):
    items, total, cap = draw.build_block(lignes, fam, px, False, False, ("auto", e))
    (p0, b0), (p1, b1) = items
    return p1.boundingRect().top() - p0.boundingRect().bottom(), cap, b1
g8, cap, pas8 = ecart(0.08); g14, _, pas14 = ecart(0.14); g20, _, pas20 = ecart(0.20)
assert pas8 < pas14 < pas20, (pas8, pas14, pas20)
assert abs(g14 - 0.14 * cap) < 0.6 and abs(g20 - 0.20 * cap) < 0.6, (g14, cap)              # l'espace d'encre est celui demandé
# accents : une capitale accentuée sur la ligne du dessous éloigne les lignes ; sans accent, non
_, _, p_acc = (lambda r: (0, 0, r[0][1][1]))(draw.build_block(["AB", "ÉCU"], fam, 80, False, False, ("auto", 0.14)))
_, _, p_sans = (lambda r: (0, 0, r[0][1][1]))(draw.build_block(["AB", "ECU"], fam, 80, False, False, ("auto", 0.14)))
assert p_acc > p_sans, (p_acc, p_sans)
# rapport fixe : inchangé
it, _, _ = draw.build_block(lignes, fam, 80, False, False, 0.68)
assert abs(it[1][1] - 80 * 0.68) < 1e-6
# une ligne : pas de pas
it, _, _ = draw.build_block(["SEUL"], fam, 80, False, False, ("auto", 0.14)); assert len(it) == 1 and it[0][1] == 0

# carte : auto par défaut ; manuel ; l'ancien rapport est retrouvé en manuel 68 %
def carte(**v):
    c = ws.new_card("tresor_donjon"); c["valeurs"]["bas.texte"] = "UTILISABLE UNE FOIS\nPAR AVENTURE"
    c["valeurs"]["titre.texte"] = "ÉPÉE DE\nBANNISSEMENT"
    c["valeurs"].update(v); return c
egal = lambda a, b: a.size() == b.size() and a.constBits().tobytes() == b.constBits().tobytes()
auto = render_card(carte(), ws.pack)
man68 = render_card(carte(**{"bas.interligne_auto": False, "bas.interligne": 0.68, "titre.interligne_auto": False, "titre.interligne": 0.68}), ws.pack)
assert not egal(auto, man68)
assert egal(auto, render_card(carte(**{"bas.interligne_auto": True}), ws.pack))                 # explicite = défaut
man90 = render_card(carte(**{"bas.interligne_auto": False, "bas.interligne": 0.90}), ws.pack)
assert not egal(auto, man90) and not egal(man68, man90)
# espace plus grand : rendu différent
assert not egal(auto, render_card(carte(**{"bas.espace_lignes": 0.30}), ws.pack))
print("test_interligne_auto OK")
