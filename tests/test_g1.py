"""Lot G1 (généricité) : format de pack obligatoire, police de repli unique, objets créés selon le format de la carte."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_engine import Pack
from yacm_engine.draw import POLICE_REPLI
from yacm_app.workspace import Workspace

SRC = ROOT / "exemples" / "cartes_classiques"
tmp = Path(tempfile.mkdtemp())

def pack_avec(fmt, police="x"):
    d = tmp / f"p{len(list(tmp.iterdir()))}"; shutil.copytree(SRC, d)
    m = json.load(open(d / "pack.json"))
    if fmt == "absent": m.pop("format")
    else: m["format"] = fmt
    if police is None: m.get("defauts", {}).pop("police", None); m.pop("defauts", None)
    json.dump(m, open(d / "pack.json", "w"))
    return Pack(d)

# 1. format : valide → aucune erreur ; absent ou invalide → erreur claire et format neutre (pas de format WHQ)
assert not pack_avec([750, 1050]).errors
for mauvais in ("absent", [0, 10], [10], "750x1050", [True, 5], [1.5, 2]):
    pk = pack_avec(mauvais)
    assert any("format" in e for e in pk.errors), (mauvais, pk.errors)
    assert tuple(pk.format) == (800, 800), pk.format

# 2. police de repli : celle du pack, sinon la constante unique du moteur
assert pack_avec([750, 1050]).police_defaut == "DejaVu Serif"
assert pack_avec([750, 1050], police=None).police_defaut == POLICE_REPLI

# 3. objets créés : mêmes valeurs qu'avant sur le format d'origine, proportionnels ailleurs, jamais hors carte
def ws_format(fmt):
    r = tmp / f"app{len(list(tmp.iterdir()))}"; shutil.copytree(ROOT / "DATA", r / "DATA"); shutil.copytree(SRC, r / "PACKS" / "cartes_classiques")
    pj = r / "PACKS" / "cartes_classiques" / "pack.json"; m = json.load(open(pj)); m["format"] = fmt; json.dump(m, open(pj, "w"))
    ws = Workspace(root=r, user=r / "u"); ws.create_project("J"); ws.open_project("j"); return ws
ws = ws_format([768, 1152]); c = ws.new_card("classique")
o, t = ws.make_image_object(c, "pique_petit.png"), ws.make_text_object(c)
assert (o["x"], o["y"], o["marge"]) == (384, 516, 16) and (t["x"], t["y"], t["l"], t["h"], t["marge"]) == (384, 576, 300, 120, 12), (o, t)
for fmt in ([63, 88], [400, 400], [1050, 750], [2000, 3000]):
    ws = ws_format(fmt); c = ws.new_card("classique"); W, H = fmt
    o, t = ws.make_image_object(c, "pique_petit.png"), ws.make_text_object(c)
    assert 0 <= o["y"] <= H and 0 < o["marge"] < W / 4, (fmt, o)
    assert t["l"] < W and t["h"] < H and t["marge"] < W / 4 and t["police"] == "DejaVu Serif", (fmt, t)
print("G1 OK")
