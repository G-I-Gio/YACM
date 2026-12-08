"""Édition des repères d'un dégradé (moteur) : couleurs hexadécimales, interpolation, outils, historique ; valeurs hostiles sans exception."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yacm_engine import degrade_edition as d

def S(*p): return [{"pos": x, "couleur": c} for x, c in p]

assert d.hex_valide("#ABC") == "#aabbcc" and d.hex_valide(" 1f2e3d ") == "#1f2e3d" and d.hex_valide("#12345") is None
for mauvais in (None, 5, "", "#gggggg", "#12345678", ["#fff"], "rouge"):
    assert d.hex_valide(mauvais) is None, mauvais
st = S((0, "#000000"), (1, "#ffffff"))
assert d.couleur_a(st, 0.5) == "#7f7f7f" and d.couleur_a(st, -3) == "#000000" and d.couleur_a(st, 9) == "#ffffff"
assert d.couleur_a(S((0.5, "#ff0000"), (0.5, "#0000ff")), 0.5) in ("#ff0000", "#0000ff")
assert d.couleur_a(S((0, "n'importe quoi"), (1, "#ffffff")), 0.2).startswith("#"), "couleur illisible : traitée comme noire"

st = S((0, "#111111"), (0.2, "#222222"), (1, "#333333"))
d.inverser(st)
assert [s["pos"] for s in st] == [1, 0.8, 0]
d.repartir(st)
assert [(s["pos"], s["couleur"]) for s in d.trier(st)] == [(0, "#333333"), (0.5, "#222222"), (1, "#111111")]
un = S((0.4, "#abcdef")); d.repartir(un); assert un[0]["pos"] == 0.0
st = S((0, "#aa0000"), (1, "#0000bb"))
d.miroir(st)
t = d.trier(st)
assert [s["pos"] for s in t] == [0, 0.5, 1.0] or [s["pos"] for s in t] == [0, 0.5, 0.5, 1.0], t
assert t[0]["couleur"] == t[-1]["couleur"] == "#aa0000" and any(s["couleur"] == "#0000bb" for s in t)
big = [{"pos": k / 40, "couleur": "#000000"} for k in range(41)]
d.miroir(big); assert len(big) <= d.MAX_REPERES

st = S((0, "#111111"), (1, "#222222"))
assert d.dupliquer(st, 0) == 2 and st[2]["pos"] == 0.5 and st[2]["couleur"] == "#111111"
assert d.dupliquer(st, 1) == 3 and st[3]["pos"] == 0.95
assert d.dupliquer(st, 9) == -1 and d.dupliquer(st, -1) == -1
plein = [{"pos": k / 100, "couleur": "#000000"} for k in range(d.MAX_REPERES)]
assert d.dupliquer(plein, 0) == -1

h = d.Historique(S((0, "#111111"), (1, "#222222")))
assert not h.peut_annuler() and not h.peut_retablir() and h.annuler() is None and h.retablir() is None
st = S((0, "#111111"), (1, "#222222"))
h.noter(st); assert not h.peut_annuler(), "rien n'a changé"
st[0]["couleur"] = "#999999"; h.noter(st)
st[1]["pos"] = 0.8; h.noter(st)
assert h.peut_annuler() and h.annuler()[1]["pos"] == 1 and h.annuler()[0]["couleur"] == "#111111" and h.annuler() is None
assert h.retablir()[0]["couleur"] == "#999999" and h.peut_retablir()
st = S((0, "#000001"), (1, "#000002")); h.noter(st)
assert not h.peut_retablir(), "une nouvelle modification efface ce qu'on pouvait rétablir"
for k in range(300):
    st[0]["pos"] = (k % 100) / 100 + 0.001 * k; h.noter(st)
n = 0
while h.annuler() is not None:
    n += 1
assert n <= d.MAX_HISTORIQUE
print("OK degrade_edition")
