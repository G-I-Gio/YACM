"""Migrations de formats : contenu des .yacmcard / .yacmdeck, config.json, deck.json (version plus ancienne → étapes ; plus récente → refusée ou conservée)."""
import json, os, sys, tempfile, zipfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine import fichiers, migrations as mg
from yacm_app.workspace import Workspace

# --- mécanique de base
def e1(o): o["a"] = o.get("a", 0) + 1; return o
def e2(o): o["b"] = True; return o
o, dep = mg.monter({"v": 1}, "v", 3, {1: e1, 2: e2}, 1, 1)
assert o == {"v": 3, "a": 1, "b": True} and dep == 1
assert mg.monter({}, "v", 1, {}, 1, 1) == ({}, 1)                  # absent = version implicite
for mauvais in ("x", True, 0, -2, None):
    assert mg.version_de({"v": mauvais}, "v", 1) == 1
try: mg.monter({"v": 5}, "v", 3, {}, 1, 1); raise AssertionError
except mg.TropRecent as e: assert "plus récente" in str(e)
try: mg.monter({"v": 1}, "v", 3, {2: e2}, 1, 2); raise AssertionError
except mg.Abandonnee: pass
try: mg.monter({"v": 1}, "v", 3, {2: e2}, 1, 1); raise AssertionError          # étape manquante
except mg.Abandonnee: pass

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
ws.open_project(ws.create_project("Essai").name)
# --- fichiers .yacmcard : format 4 écrit, puis le logiciel passe au format 5
p = ws.project / "a.yacmcard"; ws.save_card(ws.new_card("tresor_classique"), p)
assert fichiers.format_de(p) == 4
fichiers.FORMAT, fichiers.ETAPES = 5, {4: lambda d: {**d, "nouveau": 1}}
try:
    d = fichiers.read(p)
    assert d["format"] == 5 and d["nouveau"] == 1 and d["genre"] == "carte" and fichiers.format_de(p) == 4          # migré en mémoire, fichier intact
    ws.load_card(p)
    ws.save_card(ws.load_card(p), p)
    assert fichiers.format_de(p) == 5 and (ws.project / "a.yacmcard.v4.bak").exists() and fichiers.format_de(ws.project / "a.yacmcard.v4.bak") == 4
    # fichier d'un format plus récent : refusé en lecture, jamais écrasé
    futur = ws.project / "futur.yacmcard"
    with zipfile.ZipFile(futur, "w") as z: z.writestr("contenu.json", json.dumps({"format": 6, "genre": "carte", "carte": {}}))
    try: fichiers.read(futur); raise AssertionError
    except fichiers.FichierInvalide as e: assert "plus récente" in str(e)
    avant = futur.read_bytes()
    try: ws.save_card(ws.new_card("tresor_classique"), futur); raise AssertionError
    except fichiers.FichierInvalide: pass
    assert futur.read_bytes() == avant and not (ws.project / "futur.yacmcard.tmp").exists()
finally:
    fichiers.FORMAT, fichiers.ETAPES = 4, {}
# format abandonné (3) ou illisible
vieux = ws.project / "v3.yacmcard"
with zipfile.ZipFile(vieux, "w") as z: z.writestr("contenu.json", json.dumps({"format": 3, "genre": "carte", "carte": {}}))
try: fichiers.read(vieux); raise AssertionError
except fichiers.FichierInvalide as e: assert "abandonné" in str(e)

# --- config.json : version absente = 1 ; écrite à la première sauvegarde ; une version plus récente est lue telle quelle, jamais abaissée
f = ws.user / "config.json"
f.write_text(json.dumps({"langue": "fr"})); assert ws.config() == {"langue": "fr"}
ws.set_config("x", 1); assert json.loads(f.read_text())["schema"] == 1
f.write_text(json.dumps({"schema": 7, "inconnu": [1, 2]}))
c = ws.config(); assert c["inconnu"] == [1, 2] and any("plus récente" in m for m in ws.avertissements)
ws.set_config("y", 2); r = json.loads(f.read_text()); assert r["schema"] == 7 and r["inconnu"] == [1, 2] and r["y"] == 2
# étape de config : ancien fichier copié avant d'être migré à l'écriture
Workspace.SCHEMA_CONFIG, Workspace.ETAPES_CONFIG = 2, {1: lambda c: {**c, "migre": True}}
try:
    f.write_text(json.dumps({"schema": 1, "k": 1})); c = ws.config()
    assert c["migre"] and c["schema"] == 2 and (ws.user / "config.json.v1.bak").exists()
finally:
    Workspace.SCHEMA_CONFIG, Workspace.ETAPES_CONFIG = 1, {}

# --- deck.json
ws.save_deck(ws.deck()); assert json.loads((ws.project / "deck.json").read_text())["schema"] == 1
dj = ws.project / "deck.json"
dj.write_text(json.dumps({"nom": "Essai", "schema": 1, "ordre": ["a.yacmcard"]}))
Workspace.SCHEMA_DECK, Workspace.ETAPES_DECK = 2, {1: lambda d: {**d, "ajout": 5}}
try:
    d = ws.deck(); assert d["ajout"] == 5 and d["schema"] == 2 and (ws.project / "deck.json.v1.bak").exists()
finally:
    Workspace.SCHEMA_DECK, Workspace.ETAPES_DECK = 1, {}
print("ok test_migrations")
