"""Alignement du texte court dans sa zone : à gauche / centré / à droite, en haut / au milieu / en bas. Sans réglage, le rendu est celui d'avant."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QRectF
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine import Pack, draw, render_card
from yacm_engine.styles import new_card
from yacm_engine.alignement import aligner_bloc

zone = QRectF(100, 200, 500, 120)
pad = (8, 4)


def lignes(h=None, v=None, textes=("Bonjour", "le monde")):
    size, items, cap, ok = draw.fit_block(list(textes), "Garamond", False, False, zone, 40, 10, 0.9, pad)
    size, items, cap, _ = aligner_bloc((size, items, cap, ok), zone, pad, h, v, draw._descent)
    return size, items, cap


# sans réglage ou valeur inconnue : rien ne bouge
ref = lignes()
for h, v in ((None, None), ("center", "middle"), ("diagonale", "ailleurs")):
    s, items, _ = lignes(h, v)
    assert [(round(p.boundingRect().left(), 3), round(b, 3)) for p, b in items] == [(round(p.boundingRect().left(), 3), round(b, 3)) for p, b in ref[1]]

# horizontal : chaque ligne colle au bord (marge intérieure comprise)
_, items, _ = lignes("left")
assert all(abs(p.boundingRect().left() - (zone.left() + pad[0])) < 0.01 for p, _ in items)
_, items, _ = lignes("right")
assert all(abs(p.boundingRect().right() - (zone.right() - pad[0])) < 0.01 for p, _ in items)

# vertical : le bloc colle en haut / en bas ; la taille et l'horizontale ne changent pas
s0, it0, cap0 = lignes()
s1, it1, cap1 = lignes(None, "top")
assert s1 == s0
assert abs((it1[0][1] - cap1) - (zone.top() + pad[1])) < 0.01
assert abs(it1[0][0].boundingRect().left() - it0[0][0].boundingRect().left()) < 0.01
s2, it2, cap2 = lignes(None, "bottom")
assert abs((it2[-1][1] + draw._descent(it2)) - (zone.bottom() - pad[1])) < 0.01
assert it1[0][1] < it0[0][1] < it2[0][1]

# une seule ligne
_, un, cap = lignes("left", "top", ("Titre",))
assert abs(un[0][0].boundingRect().left() - (zone.left() + pad[0])) < 0.01 and abs(un[0][1] - cap - (zone.top() + pad[1])) < 0.01

# dans une vraie carte : réglage absent = réglage par défaut = rendu inchangé ; un réglage change l'image
pack = Pack(ROOT / "PACKS" / "warhammer_quest")
c = new_card(pack, "tresor_classique")
c["valeurs"]["titre.texte"] = "Épée"
base, _ = render_card(c, pack, with_report=True)
c["valeurs"]["titre.alignement"] = "center"
c["valeurs"]["titre.alignement_v"] = "middle"
same, _ = render_card(c, pack, with_report=True)
assert base == same, "les valeurs par défaut doivent donner le rendu d'avant"
c["valeurs"]["titre.alignement"] = "left"
left, _ = render_card(c, pack, with_report=True)
assert left != base
c["valeurs"]["titre.alignement"] = "center"
c["valeurs"]["titre.alignement_v"] = "top"
top, _ = render_card(c, pack, with_report=True)
assert top != base

# texte riche (blocs) : à gauche par défaut, centré ou à droite sur demande
c = new_card(pack, "tresor_classique")
c["valeurs"]["flux.lore"] = "Une courte phrase d'ambiance."
c["valeurs"]["flux.regles"] = "Règle courte."
base, _ = render_card(c, pack, with_report=True)
c["valeurs"]["flux.alignement"] = "left"
assert render_card(c, pack, with_report=True)[0] == base, "à gauche = rendu d'avant"
c["valeurs"]["flux.alignement"] = "center"
centre = render_card(c, pack, with_report=True)[0]
c["valeurs"]["flux.alignement"] = "right"
droite = render_card(c, pack, with_report=True)[0]
assert centre != base and droite != base and centre != droite
print("OK test_alignement_texte")
