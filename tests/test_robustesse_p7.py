"""Corrections post-audit : deck.json illisible sauvegardé, style écrit de façon atomique, carte illisible jamais perdue à l'annulation."""
import os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import styles as S

tmp = Path(tempfile.mkdtemp())
ws = Workspace(root=Path(__file__).resolve().parent.parent, user=tmp)
ws.create_project("Essai")
projets = [p for p in (tmp / "PROJETS").iterdir() if p.is_dir()]
assert projets, "aucun projet créé"
ws.open_project(projets[0].name)
f = ws.project / "deck.json"

# 1. deck.json illisible : copie conservée, avertissement, une seule fois pour le même contenu
f.write_text("{pas du json", encoding="utf-8")
d = ws.deck(); assert d["ordre"] == []
cop = ws.project / "deck.json.corrompu"
assert cop.exists() and cop.read_text(encoding="utf-8") == "{pas du json" and len(ws.avertissements) == 1
ws.deck(); ws.deck(); assert len(ws.avertissements) == 1 and not (ws.project / "deck.json.corrompu2").exists()
ws.save_deck(d)                                                     # l'enregistrement écrase deck.json, mais la copie reste
assert cop.exists() and f.read_text(encoding="utf-8").startswith("{")
f.write_text("[autre contenu illisible", encoding="utf-8"); ws.deck()
assert (ws.project / "deck.json.corrompu2").exists() and len(ws.avertissements) == 2

# 2. écriture d'un style : atomique (pas de .tmp restant, remplacement complet)
class P: user = tmp / "stylepack"
r = S.write_user_style(P, {"id": "x", "nom": "X"}); assert r.exists() and not list(r.parent.glob("*.tmp"))
S.write_user_style(P, {"id": "x", "nom": "Y"}); assert '"Y"' in r.read_text(encoding="utf-8")

# 3. carte illisible : état None sans exception ; l'annulation ne la supprime pas
bad = ws.project / "mauvaise.yacmcard"; bad.write_text("pas une carte", encoding="utf-8")
assert ws._state_of(bad) is None and ws._state_of(ws.project / "absente.yacmcard") is None
op = ws.journal.add_op("création", {"mauvaise.yacmcard": (None, {"dummy": 1})}, {}, "creation")
assert op
ws.avertissements.clear()
ws.undo_op(op["id"], force=True)
assert bad.exists() and bad.read_text(encoding="utf-8") == "pas une carte"      # une carte illisible n'est jamais supprimée par une annulation
print("ok robustesse")
