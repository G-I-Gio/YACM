"""P5.16 : correctifs de l'audit — objets sur les dos, journal par deck, suppression de carte, ordre périmé."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import ordre
from yacm_engine.styles import new_card

ws = Workspace(user=Path(tempfile.mkdtemp()))
pack = ws.pack

# 1. chaque type dessine les objets dessus ET dessous
for tid, t in pack.types.items():
    if t.get("abstrait"):
        continue
    nodes = [i for i in t["graphe"].values() if pack.nodes[i["noeud"]].id == "objets_libres"]
    if nodes:
        flags = {bool(i.get("entrees", {}).get("dessus", False)) for i in nodes}
        assert flags == {True, False}, (tid, flags)

# 2. nouveau deck / exemple / fermeture : le journal repart de zéro
ws.create_project("A"); ws.open_project(next(p.name for p in (ws.user / "PROJETS").iterdir()))
ws.journal.record("x.yacm", {"a": 1}, "v")
ws.start_new_deck_session("B"); assert not ws.journal.versions
ws.journal.record("x.yacm", {"a": 1}, "v"); ws.close_project(); assert not ws.journal.versions

# 3. suppression d'une carte : journalisée, annulable, pas d'héritage silencieux
ws.start_new_deck_session("C")
style = next(s for s, x in pack.styles.items() if x.get("variante"))
c = new_card(pack, style); p = ws.project / "carte.yacm"; ws.save_card(c, p)
ws.journal_note(p, c, "départ")
ws.delete_card(p); assert not p.exists()
assert ws.journal.latest("carte.yacm")["etat"] is None
op = ws.journal.history_ops()[0]; assert op["kind"] == "suppression"
ws.undo_op(op["id"]); assert p.exists()

# 4. ordre : le jeton d'un objet supprimé ne reste pas
c = new_card(pack, style); t = pack.types[c["type"]]
c["objets"] = [{"id": "o1", "kind": "texte", "x": 0, "y": 0}, {"id": "o2", "kind": "texte", "x": 0, "y": 0}]
seq, _ = ordre.sequence(pack, c, t); seq.remove("obj:o2"); seq.insert(0, "obj:o2"); ordre.set_order(pack, c, t, seq)
assert c.get("ordre")
c["objets"].pop(0); ordre.normalize(pack, c, t)
assert "obj:o1" not in (c.get("ordre") or [])
c["objets"].pop(0); ordre.normalize(pack, c, t)
assert "ordre" not in c
print("ok")
