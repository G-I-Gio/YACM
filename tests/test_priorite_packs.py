"""Un pack installé par l'utilisateur ne masque pas le pack livré de même version ; une version plus récente l'emporte."""
import json, os, shutil, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
shipped = ws.available_packs()["warhammer_quest"]
assert shipped.parent == ROOT / "PACKS"
ver = json.load(open(shipped / "pack.json"))["version"]
copie = tmp / "PACKS" / "warhammer_quest"
shutil.copytree(shipped, copie)
assert ws.available_packs()["warhammer_quest"] == shipped, "copie identique : le livré doit gagner"
m = json.load(open(copie / "pack.json")); m["version"] = "0.0.9"
json.dump(m, open(copie / "pack.json", "w"))
assert ws.available_packs()["warhammer_quest"] == shipped, "copie plus ancienne : le livré doit gagner"
m["version"] = "99.0.0"
json.dump(m, open(copie / "pack.json", "w"))
assert ws.available_packs()["warhammer_quest"] == copie, "copie plus récente : elle doit gagner"
print("OK")
