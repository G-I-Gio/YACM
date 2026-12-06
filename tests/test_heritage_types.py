"""Héritage des types : une clé à `null` dans l'instance d'un type fille retire la clé héritée ; `evenement` et `piece` héritent de `standard`
et ne déclarent que leurs différences (valeurs effectives inchangées)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine.pack import Pack
from yacm_engine.heritage import deep_merge as _deep_merge

# fusion : valeur remplacée, dictionnaire fusionné, null = clé retirée, la source n'est pas modifiée
a = {"x": 1, "d": {"p": 1, "q": 2}, "l": [1, 2]}
b = {"x": None, "d": {"q": None, "r": 3}, "l": [9], "n": 5}
assert _deep_merge(a, b) == {"d": {"p": 1, "r": 3}, "l": [9], "n": 5} and a == {"x": 1, "d": {"p": 1, "q": 2}, "l": [1, 2]}

pk = Pack(ROOT / "PACKS" / "warhammer_quest", user=Path(tempfile.mkdtemp()))
assert not pk.errors, pk.errors
ev, pi = pk.types["evenement"], pk.types["piece"]
assert ev["_parent"] == pi["_parent"] == "standard"
g = ev["graphe"]
assert g["haut"]["etat"] == "non" and g["bordures"]["etat"] == "oui" and g["titre"]["entrees"]["taille_max"] == 84 and g["flux"]["entrees"]["extension_h"] == 0
assert "lore" not in g["flux"].get("etats", {}) and "regles" not in g["flux"].get("etats", {})        # retirés de l'héritage, pas mis à null
assert g["flux"]["entrees"]["lore_italique"] is True and g["flux"]["entrees"]["largeur_min_ligne"] == 345.3      # le reste vient de standard
h = pi["graphe"]
assert not {"bordures", "pastille", "restriction", "haut", "bas"} & set(h) and {"bandeau_haut", "bandeau", "contour"} <= set(h)
assert h["titre"]["entrees"]["taille_max"] == 90 and h["flux"]["entrees"]["etend_si_absents"] == [] and h["flux"]["entrees"]["largeur_min_ligne"] == 304.7
assert pi["pile"][-1] == "contour" and set(pi["pile"]) == set(h)
print("OK héritage des types")
