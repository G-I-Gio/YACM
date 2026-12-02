"""Historique de session : versions par carte, opérations du deck, annulation non destructive, conflits, limites."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_app.workspace import Workspace
from yacm_engine.journal import Journal, sig

# --- le journal seul
j = Journal(max_versions=3, max_ops=2)
for i in range(5):
    j.record("a", {"n": i}, f"v{i}")
assert [v["label"] for v in j.history("a")] == ["v4", "v3", "v2"]           # plafond par carte, plus récente d'abord
assert j.record("a", {"n": 4}, "doublon")["label"] == "v4" and len(j.history("a")) == 3
j.set_limits(2, 2); assert len(j.history("a")) == 2
j.add_op("o1", {"a": ({"n": 4}, {"n": 5}), "b": (None, {"x": 1})})
assert j.add_op("rien", {"a": ({"n": 5}, {"n": 5})}) is None
j.add_op("o2", {"a": ({"n": 5}, {"n": 6})}); j.add_op("o3", {"a": ({"n": 6}, {"n": 7})})
assert [o["label"] for o in j.history_ops()] == ["o3", "o2"]                  # plafond d'opérations
op = j.history_ops()[0]
assert j.plan_undo(op, {"a": {"n": 7}})["restaurer"] == {"a": {"n": 6}}
assert j.plan_undo(op, {"a": {"n": 99}})["conserver"] == {"a": "modifiée depuis"}
assert j.plan_undo(op, {"a": {"n": 99}}, force=True)["restaurer"] == {"a": {"n": 6}}
assert j.plan_undo(op, {"a": {"n": 6}})["deja"] == ["a"]

# --- verrouiller / supprimer
j = Journal(max_versions=3, max_ops=2)
for i in range(3):
    j.record("a", {"n": i}, f"v{i}")
ids = [v["id"] for v in j.history("a")]                                        # plus récente d'abord
assert not j.can_delete("a", ids[0])                                           # la plus récente est protégée
assert j.can_delete("a", ids[2])
j.set_lock(ids[2], True)
assert not j.can_delete("a", ids[2]) and not j.delete_version("a", ids[2])
for i in range(3, 9):
    j.record("a", {"n": i}, f"v{i}")
labels = [v["label"] for v in j.history("a")]
assert "v0" in labels and len(labels) == 4, labels                              # la verrouillée survit à la limite et ne la consomme pas
j.set_lock(ids[2], False); j.record("a", {"n": 9}, "v9")
assert "v0" not in [v["label"] for v in j.history("a")]
vid = j.history("a")[2]["id"]
assert j.delete_version("a", vid) and all(v["id"] != vid for v in j.history("a")) and j.get(vid) is None
o1 = j.add_op("o1", {"a": ({"n": 9}, {"n": 10})}); j.set_op_lock(o1["id"], True)
for k in range(5):
    j.add_op(f"x{k}", {"a": ({"n": 10 + k}, {"n": 11 + k})})
assert o1 in j.ops and len(j.ops) == 3                                          # l'opération verrouillée ne compte pas dans la limite
assert not j.delete_op(o1["id"]) and j.get(o1["cartes"]["a"][0]) is not None
for _ in range(60):
    j.record("a", {"z": _}, "bruit")
assert j.get(o1["cartes"]["a"][0]) is not None and j.get(o1["cartes"]["a"][1]) is not None     # versions citées par une opération verrouillée : protégées
j.set_op_lock(o1["id"], False); assert j.delete_op(o1["id"]) and j.op(o1["id"]) is None

# --- dans un deck : série, enregistrements, annulation
ws = Workspace(user=Path(tempfile.mkdtemp()))
ws.create_project("Dos"); ws.open_project("dos")
m = ws.new_card("dos_valeur_catacombes")
lg = ws.serie_lignes_defaut("dos_valeur")
lg[0]["valeurs"]["valeur"] = "D11-D14"
r = ws.generate_series(m, lg, "Essai"); sid = r["serie"]
assert r["creees"] == 4
ops = ws.journal.history_ops()
assert len(ops) == 1 and ops[0]["label"] and len(ops[0]["cartes"]) == 4
files = {f.stem: f for f in ws.card_files()}
assert len(files) == 4

# annuler la génération : les cartes créées disparaissent (elles n'ont pas bougé depuis), le modèle de série aussi
plan = ws.undo_preview(ops[0]["id"])
assert len(plan["restaurer"]) == 4 and not plan["conserver"]
ws.undo_op(ops[0]["id"])
assert ws.card_files() == [] and not (ws.deck().get("series") or {}).get(sid)
# … et l'annulation est elle-même une opération : on peut la défaire (les cartes reviennent)
ops = ws.journal.history_ops()
assert ops[0]["kind"] == "annulation"
ws.undo_op(ops[0]["id"])
assert len(ws.card_files()) == 4 and ws.deck()["series"][sid]

# modification « toutes » : opération globale + versions par carte
files = {f.stem: f for f in ws.card_files()}
old = ws.load_card(files["d11"]); new = ws.load_card(files["d11"]); new["valeurs"]["niveau.texte"] = "NIVEAU 7"
ch = ws.series_changes(old, new)
ws.save_series_edit(new, files["d11"], ch, "toutes")
op = ws.journal.history_ops()[0]
assert "toutes" in op["label"] and len(op["cartes"]) == 4 and op["series"]
assert all(ws.load_card(f)["valeurs"]["niveau.texte"] == "NIVEAU 7" for f in files.values())
assert len(ws.card_history(files["d12"])) >= 2                              # versions avant / après sur chaque carte

# conflit : une carte modifiée depuis est conservée, sauf « écraser quand même »
c12 = ws.load_card(files["d12"]); c12["valeurs"]["niveau.texte"] = "A MOI"
with ws.journaled("Enregistrement", [files["d12"]]):
    ws.save_card(c12, files["d12"])
plan = ws.undo_preview(op["id"])
assert list(plan["conserver"]) == ["d12.yacmcard"] and len(plan["restaurer"]) == 3
rep = ws.undo_op(op["id"])
assert ws.load_card(files["d11"])["valeurs"]["niveau.texte"] != "NIVEAU 7" and ws.load_card(files["d12"])["valeurs"]["niveau.texte"] == "A MOI"
last = ws.journal.history_ops()[0]
rep = ws.undo_op(op["id"], force=True)                                       # forcer : d12 revient aussi
assert ws.load_card(files["d12"])["valeurs"]["niveau.texte"] != "A MOI"

# versions d'une carte : revenir à une version, sans rien perdre
h = ws.card_history(files["d12"])
n0 = len(h)
other = next(v for v in h if v["sig"] != h[0]["sig"])                          # une version différente de l'état actuel
card = ws.restore_card_version(files["d12"], other["id"])
assert ws.load_card(files["d12"]) == card and sig(card) == other["sig"]
h2 = ws.card_history(files["d12"])
assert len(h2) == n0 + 1 and h2[0]["label"].startswith("Restauration") and h2[0]["sig"] == other["sig"]   # nouvelle entrée, rien d'effacé
assert any(v["id"] == other["id"] for v in h2)
ws.restore_card_version(files["d12"], h[0]["id"])                              # on peut revenir en avant
assert sig(ws.load_card(files["d12"])) == h[0]["sig"]

# enregistrement simple d'une carte : une version, pas d'opération du deck
nb_ops = len(ws.journal.ops)
c = ws.load_card(files["d13"]); c["valeurs"]["titre.texte"] = "ZZ"
with ws.journaled("Enregistrement", [files["d13"]]):
    ws.save_card(c, files["d13"])
assert len(ws.journal.ops) == nb_ops and ws.card_history(files["d13"])[0]["label"] == "Enregistrement"

# le journal est vidé à l'ouverture d'un deck
ws.create_project("Autre"); ws.open_project("autre")
assert ws.journal.ops == [] and ws.journal.versions == {}
# limites réglables, mémorisées
ws.journal_limits(7, 9)
assert ws.journal.max_versions == 7 and ws.journal.max_ops == 9 and ws.config()["historique_versions"] == 7
ws.open_project("autre"); assert ws.journal.max_versions == 7
print("OK")
