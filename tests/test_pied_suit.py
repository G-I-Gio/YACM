"""Texte du bas : taille max qui suit celle du texte principal, coupure en deux lignes automatique, mentions sans retour en dur."""
import os, sys, json
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine.pack import Pack
from yacm_engine import styles as sty
from yacm_engine.graph import render_card

pk = Pack(ROOT / "PACKS" / "warhammer_quest")
assert not pk.errors, pk.errors

# 1. plus aucun retour à la ligne en dur dans les mentions ni dans les styles
for f in (ROOT / "PACKS/warhammer_quest/mentions").glob("*.json"):
    for m in json.load(open(f, encoding="utf-8")).get("mentions", []):
        assert "\n" not in m, (f.name, m)
for f in (ROOT / "PACKS/warhammer_quest/styles").glob("*.json"):
    v = json.load(open(f, encoding="utf-8")).get("valeurs", {}).get("bas.texte")
    assert not v or "\n" not in v, f.name

# 2. la taille max du bas peut suivre celle du texte principal (case cochée ; décochée par défaut : le bas prend la plus grande taille possible)
def rendu(sid, vals):
    c = sty.new_card(pk, sid); c.setdefault("valeurs", {}).update({"bas.suit_actif": True, **vals})
    return render_card(c, pk)
a = rendu("evenement_simple", {"flux.taille_max": 30, "bas.texte": "ABC"})
b = rendu("evenement_simple", {"flux.taille_max": 30, "bas.texte": "ABC", "bas.suit_actif": False, "bas.taille_max": 30})
assert a == b, "suivre à 100 % == même valeur saisie à la main"
c = rendu("evenement_simple", {"flux.taille_max": 20, "bas.texte": "ABC"})
d = rendu("evenement_simple", {"flux.taille_max": 30, "bas.texte": "ABC", "bas.suit_actif": False, "bas.taille_max": 20})
assert c.size() == d.size()
e = rendu("evenement_simple", {"flux.taille_max": 30, "bas.texte": "ABC", "bas.suit_rapport": 50})
f = rendu("evenement_simple", {"flux.taille_max": 15, "bas.texte": "ABC"})
assert e == f, "rapport 50 % == moitié de la taille"
print("ok test_pied_suit")
