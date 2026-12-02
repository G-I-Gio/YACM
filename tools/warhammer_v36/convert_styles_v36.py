"""AVERTISSEMENT — outil propre au pack Warhammer Quest et à la V3.6 (dossier ref_v36). À ne PAS inclure dans une release publique du logiciel.

Convertit les styles V3.6 des types « standard » et « événement » en styles de pack (valeurs à plat).

Pour chaque style V3 : on crée la carte neuve avec l'ancien code, on la migre (migrate_v36) et on garde ses valeurs gérées.
Usage : python tools/warhammer_v36/convert_styles_v36.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "warhammer_v36"))
sys.path.insert(0, str(ROOT / "ref_v36" / "WQ_CardMaker_V3.6" / "app"))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from wqcards.core import Data  # noqa: E402
from migrate_v36 import TYPES, migrate  # noqa: E402
from yacm_engine import Pack  # noqa: E402
from yacm_engine.styles import managed_map  # noqa: E402
from yacm_engine.uimodel import element_keys  # noqa: E402

d = Data(root=ROOT / "ref_v36" / "WQ_CardMaker_V3.6" / "DATA", user=tempfile.mkdtemp())
pack = Pack(ROOT / "PACKS" / "warhammer_quest")
out_dir = ROOT / "PACKS" / "warhammer_quest" / "styles"
out_dir.mkdir(exist_ok=True)
only = set(sys.argv[1:])      # ids à (re)générer ; sans argument : tous (écrase les retouches faites à la main !)
for sid, st in d.styles.items():
    if st["type"] not in TYPES or (only and sid not in only):
        continue
    tid = TYPES[st["type"]]
    card = migrate(d.new_card(sid), d)
    mm = managed_map(pack, tid)
    vals = {a: v for a, v in card["valeurs"].items() if a in mm}
    base = {k: sp["defaut"] for k, sp in element_keys(pack, tid).items()}
    etats = {k: v for k, v in card["etats"].items() if k in base and base[k] != v}
    obj = {"id": sid, "nom": st["nom"], "groupe": st.get("groupe", ""), "ordre": st.get("ordre", 999), "type": tid,
           "variante": True, "valeurs": vals, "etats": etats}
    (out_dir / f"{sid}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(sid, "->", tid, len(vals), "valeurs")
