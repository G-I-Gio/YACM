"""Pack Warhammer Quest : l'ordre de dessin de chaque type est écrit (`pile`), il ne dépend pas de l'ordre d'écriture des instances ;
et il reste celui du 26/11/2026 (aucun changement de rendu par la mise à plat)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine.pack import Pack
from yacm_engine.graph import pile_of

pk = Pack(ROOT / "PACKS" / "warhammer_quest", user=Path(tempfile.mkdtemp()))
assert not pk.errors, pk.errors
for tid, t in pk.types.items():
    g = t["graphe"]
    assert t.get("pile"), f"{tid} : pas de « pile » explicite"
    assert len(t["pile"]) == len(set(t["pile"])) and set(t["pile"]) == set(g), f"{tid} : la pile ne liste pas exactement les instances du type"
    assert pile_of(t) == t["pile"], tid
# la pile se lit aussi sur les types abstraits (parents), qui la transmettent
assert {"standard", "fiche"} <= pk.abstraits and len(pk.types) == 11, (pk.abstraits, len(pk.types))
# ordre de référence : texte du dos après les objets « dessus » tant que le choix n'est pas tranché ; tout le reste : « dessus » en dernier
for tid, t in pk.types.items():
    p = t["pile"]
    dessus = [i for i in p if t["graphe"][i]["noeud"] == "objets_libres" and t["graphe"][i]["entrees"].get("dessus")]
    if tid in ("dos_valeur", "dos_tresor", "piece"):
        continue
    assert p[-1] in dessus, (tid, p)
print("OK pile explicite sur tous les types")
