"""Ordre de dessin personnalisé : mêmes pixels qu'avant tant qu'il n'y a pas d'ordre, calcul inchangé, ordre réellement appliqué."""
import copy, os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import ordre
from yacm_engine.graph import render_card

ws = Workspace(user=Path(tempfile.mkdtemp()))
pk = ws.pack

def card_of(tid):
    sid = [s for s, x in pk.styles.items() if x.get("type") == tid and x.get("variante")]
    return ws.new_card(sid[0] if sid else None)

def diff(a, b):
    n = mx = 0
    for y in range(a.height()):
        for x in range(a.width()):
            p, q = a.pixel(x, y), b.pixel(x, y)
            if p != q:
                n += 1
                mx = max(mx, max(abs(((p >> s) & 255) - ((q >> s) & 255)) for s in (0, 8, 16, 24)))
    return n, mx

# 1. l'ordre par défaut reconnu : pas de clé, pas de feuilles
for tid in ws.types:
    c = card_of(tid)
    t = pk.types[c["type"]]
    seq, custom = ordre.sequence(pk, c, t)
    assert not custom and seq == ordre.default_sequence(pk, c, t)
    c["ordre"] = list(reversed(seq)); c["ordre"] = list(seq)               # même ordre écrit à la main = pas personnalisé
    assert ordre.sequence(pk, c, t)[1] is False

# 2. réconciliation : jetons disparus retirés, nouveaux insérés après leur prédécesseur d'origine
base = ["a", "b", "c", "d"]
assert ordre.reconcile(base, ["d", "x", "a", "c"]) == ["d", "a", "b", "c"], ordre.reconcile(base, ["d", "x", "a", "c"])
assert ordre.reconcile(base, []) == base

# 3. l'ordre change vraiment l'image; la carte rendue sans ordre n'est pas modifiée
c = card_of("tresor")
t = pk.types[c["type"]]
o1 = ws.make_text_object(c); o1.update(x=384, y=300, id="a1", dessus=False)
o2 = ws.make_text_object(c); o2.update(x=420, y=330, id="a2", dessus=False)
o1["markup"] = "<b>AAAA</b>"; o2["markup"] = "<b>BBBB</b>"
c["objets"] = [o1, o2]
img0 = render_card(c, pk)
seq0 = ordre.sequence(pk, c, t)[0]
assert seq0.index("obj:a1") < seq0.index("obj:a2")
c2 = copy.deepcopy(c)
assert ordre.move(pk, c2, t, "obj:a1", +1, ["obj:a1", "obj:a2"])         # a1 passe devant a2
assert c2["ordre"].index("obj:a1") > c2["ordre"].index("obj:a2")
img1 = render_card(c2, pk)
n, mx = diff(img0, img1)
assert n > 10, n                                                        # les deux textes se recouvrent : l'image change
# remettre dans l'ordre d'origine : même image qu'avant (pixels identiques, chemin sans feuilles)
assert ordre.move(pk, c2, t, "obj:a1", -1, ["obj:a1", "obj:a2"]) and "ordre" not in c2
assert diff(img0, render_card(c2, pk)) == (0, 0)

# 4. le calcul ne dépend pas de l'ordre : mêmes éléments rapportés, mêmes avertissements
_, rep0 = render_card(c, pk, with_report=True)
_, rep1 = render_card(ordre_c := (lambda cc: (ordre.move(pk, cc, t, "obj:a1", +1, ["obj:a1", "obj:a2"]), cc)[1])(copy.deepcopy(c)), pk, with_report=True)
assert sorted(i["key"] for i in rep0.items) == sorted(i["key"] for i in rep1.items)
assert rep0.warnings == rep1.warnings
# l'objet le plus haut est le dernier de la liste pour le clic (parcours inversé)
objs = [i["key"] for i in rep1.items if i["key"].startswith("obj:")]
assert objs == ["obj:a2", "obj:a1"], objs

# 5. passer un objet au-dessus d'un calque du modèle change le rendu; chemin « feuilles » équivalent au chemin direct
for tid in ws.types:
    cc = card_of(tid)
    cc["objets"] = [dict(o1, dessus=False), dict(o2, dessus=True)]
    a = render_card(cc, pk)
    real = ordre.sequence
    ordre.sequence = lambda pk_, card, t_: (real(pk_, card, t_)[0], True)
    try:
        b = render_card(cc, pk)
    finally:
        ordre.sequence = real
    n, mx = diff(a, b)
    assert n <= 40 and mx <= 2, (tid, n, mx)                              # arrondis de composition seulement
# 6. l'ordre est un réglage de série comme les autres
old = copy.deepcopy(c); new = copy.deepcopy(c2)
ordre.move(pk, new, t, "obj:a1", +1, ["obj:a1", "obj:a2"])
assert "ordre" in ws.series_changes(old, new)
tgt = copy.deepcopy(old)
ws._field_set(tgt, "ordre", ws._field_get(new, "ordre"))
assert tgt["ordre"] == new["ordre"]
ws._field_set(tgt, "ordre", None)
assert ordre.sequence(pk, tgt, t)[1] is False
print("OK")
