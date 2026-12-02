"""Héritage des styles : `etend` (valeurs et états repris d'un style parent, `abstrait` = jamais proposé), le pack Warhammer l'utilise sans changer
aucun style résolu, et l'embarquement d'un fichier emporte les parents."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine.heritage import resoudre_styles
from yacm_engine.pack import Pack
from yacm_engine import fichiers, styles as sty

# --- règles de fusion
S = {
    "base": {"id": "base", "abstrait": True, "type": "t", "groupe": "G", "valeurs": {"a": 1, "b": 2, "c": 3}, "etats": {"x": "oui"}},
    "fils": {"id": "fils", "nom": "Fils", "etend": "base", "variante": True, "valeurs": {"b": 20, "c": None, "d": 4}, "etats": {"y": "non"}},
    "petit": {"id": "petit", "nom": "Petit-fils", "etend": "fils", "valeurs": {"a": 10}},
    "orphelin": {"id": "orphelin", "etend": "inconnu", "valeurs": {"z": 1}},
    "boucle1": {"id": "boucle1", "etend": "boucle2", "valeurs": {}}, "boucle2": {"id": "boucle2", "etend": "boucle1", "valeurs": {}},
}
err = []
R = resoudre_styles(S, err)
assert "base" not in R                                                         # abstrait : jamais proposé
assert R["fils"]["valeurs"] == {"a": 1, "b": 20, "c": None, "d": 4}, R["fils"]["valeurs"]   # `null` est une valeur ici, il ne retire rien
assert R["fils"]["etats"] == {"x": "oui", "y": "non"} and R["fils"]["type"] == "t" and R["fils"]["groupe"] == "G"
assert "abstrait" not in R["fils"] and "etend" not in R["fils"] and R["fils"]["variante"] is True
assert R["petit"]["valeurs"] == {"a": 10, "b": 20, "c": None, "d": 4} and R["petit"]["_ancetres"] == ["fils", "base"] and "variante" not in R["petit"]
assert any("orphelin" in e and "inconnu" in e for e in err) and any("circulaire" in e for e in err), err
assert S["fils"]["etend"] == "base" and S["base"]["valeurs"] == {"a": 1, "b": 2, "c": 3}      # l'entrée n'est pas modifiée

# --- pack Warhammer Quest : 28 styles proposés, parents abstraits cachés, valeurs résolues complètes
u = Path(tempfile.mkdtemp())
pk = Pack(ROOT / "PACKS" / "warhammer_quest", user=u)
assert not pk.errors, pk.errors
assert len(pk.styles) == 28 and not [s for s in pk.styles if s.endswith("_commun")], len(pk.styles)
assert pk.styles["dos_sort_attaque"]["_ancetres"] == ["dos_sort_commun", "dos_simple_commun"]
assert len(pk.styles["tresor_classique"]["valeurs"]) == 31 and len(pk.styles["dos_valeur_donjon"]["valeurs"]) == 45       # les valeurs reprises sont bien là
assert sty.resolve_style(pk, "tresor_donjon")["bas.police"] == pk.styles["tresor_donjon"]["valeurs"]["bas.police"]   # valeur venue du parent
brut = [p for p in (ROOT / "PACKS/warhammer_quest/styles").glob("*.json")]
assert len(brut) == 39 and sum(1 for p in brut if p.name.endswith("_commun.json")) == 11                                   # 28 styles + 11 parents

# --- embarquement : un fichier qui utilise un style hérité emporte ses parents
c = sty.new_card(pk, "dos_sort_attaque")
fich = fichiers.pack_files(pk, "minimal", [c])
noms = {k for k in fich if k.startswith("styles/")}
assert {"styles/dos_sort_attaque.json", "styles/dos_sort_commun.json", "styles/dos_simple_commun.json"} <= noms, noms
print("OK héritage des styles")
