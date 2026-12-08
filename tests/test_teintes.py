"""Famille de couleur d'un dégradé (moteur) : teintes, neutres, valeurs hostiles sans exception."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yacm_engine import teintes as t

def S(*c): return [{"pos": i / max(1, len(c) - 1), "couleur": x} for i, x in enumerate(c)]
for stops, attendu in ((S("#ff0000", "#cc0000"), "rouge"), (S("#ff8000", "#ff9020"), "orange"), (S("#ffee00", "#ddcc00"), "jaune"), (S("#087840", "#20a060"), "vert"),
                       (S("#00cccc", "#00aaaa"), "cyan"), (S("#0000ff", "#0044aa"), "bleu"), (S("#8800ff", "#7000cc"), "violet"), (S("#ff44aa", "#ee3399"), "rose"),
                       (S("#000000", "#222222"), "neutre"), (S("#ffffff", "#eeeeee"), "neutre"), (S("#808080", "#909090"), "neutre")):
    assert t.famille_degrade(stops) == attendu, (stops, t.famille_degrade(stops), attendu)
assert t.famille_couleur("#f00") == "rouge" and t.famille_couleur("n'importe quoi") == "neutre" and t.famille_couleur(None) == "neutre"
for hostile in (None, 5, "x", [], [None], [{}], [{"pos": "a", "couleur": "#fff"}], [{"pos": float("nan"), "couleur": "#fff"}, {"pos": float("inf"), "couleur": "#000"}],
                [{"pos": 0, "couleur": 5}], {"a": 1}, [{"pos": 10 ** 400, "couleur": "#fff"}], [{"pos": 0.5, "couleur": "#ff0000"}]):
    assert t.famille_degrade(hostile) in dict(t.FAMILLES), hostile
assert len({c for c, _ in t.FAMILLES}) == len(t.FAMILLES)
print("OK teintes")
