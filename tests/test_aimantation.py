"""Aimantation (moteur) : pas en px / mm, repères, priorités, seuil, grille."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yacm_engine import aimantation as a

assert a.pas_en_px(1, "mm", 15) == 15 and a.pas_en_px(12, "px", 15) == 12 and a.pas_en_px(0.01, "px", 15) == a.PAS_MIN_PX
assert a.multiple_proche(31, 15) == 30 and a.multiple_proche(23, 15) == 30 and a.multiple_proche(7, 15, 5) == 5
assert a.lignes_grille(10, 35) == [0, 10, 20, 30] and a.lignes_grille(10, 30)[-1] == 30
assert a.trois(10, 20) == [10, 20, 30]

xs, ys = a.reperes_carte(780, 1230)
assert [v for v, _ in xs] == [0, 390, 780] and [v for v, _ in ys] == [0, 615, 1230]
sx, sy = a.reperes_securite(780, 1230, 45)
assert [v for v, _ in sx] == [45, 735] and [v for v, _ in sy] == [45, 1185]
ex, ey = a.reperes_boites([(100, 200, 50, 40)])
assert [(v, p) for v, p in ex] == [(100, a.ELEMENT), (125, a.ELEMENT), (150, a.ELEMENT)] and [v for v, _ in ey] == [200, 220, 240]

# seuil : bord à 5 → colle à 0 ; à 7 → ne bouge pas
assert a.aimanter_axe(a.trois(5, 100), xs, 6) == (-5, [0])
assert a.aimanter_axe(a.trois(7, 100), xs, 6) == (0.0, [])
# milieu sur le milieu de la carte
d, g = a.aimanter_axe(a.trois(341, 100), xs, 6)
assert d == -1 and g == [390.0]
# priorité : un repère d'élément (loin) l'emporte sur la carte (proche) si les deux sont dans le seuil
cibles = [(0.0, a.CARTE), (4.0, a.ELEMENT)]
assert a.aimanter_axe([1.0, 50, 100], cibles, 6)[0] == 3.0
# grille seule : colle à la ligne la plus proche, sans repère visible (la grille est déjà affichée)
d, g = a.aimanter_axe(a.trois(31, 100), [], 6, 15)
assert d == -1 and g == [], (d, g)
# la carte l'emporte sur la grille
d, g = a.aimanter_axe(a.trois(3, 100), xs, 6, 15)
assert d == -3 and g == [0.0]
# rien à portée : aucun décalage
assert a.aimanter_axe(a.trois(100, 100), [], 6, 0) == (0.0, [])
print("OK test_aimantation")
