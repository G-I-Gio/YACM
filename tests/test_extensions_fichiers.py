"""Extensions de fichiers : seuls .yacmcard / .yacmdeck existent ; le format V3 (.wqcard / .wqdeck, JSON brut) n'est plus lu."""
import os, sys, tempfile, json
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine import fichiers
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
ws.open_project(ws.create_project("Essai").name)
c1 = ws.new_card("tresor_classique"); p1 = ws.unique_card_path("epee"); ws.save_card(c1, p1)
assert p1.suffix == ".yacmcard" and fichiers.cartes_dans(ws.project) == [p1]
# un ancien fichier .wqcard n'est plus une carte du deck : ni listé, ni compté comme nom pris
vieux = ws.project / "hache.wqcard"; vieux.write_bytes(p1.read_bytes())
assert [p.name for p in ws.card_files()] == ["epee.yacmcard"] and ws.unique_card_path("hache").name == "hache.yacmcard"
# une carte V3 (JSON brut sans « format ») est refusée avec un message clair, y compris sous une extension actuelle
v3 = tmp / "v3.yacmcard"; v3.write_text(json.dumps({"version": 3, "type": "tresor", "textes": {"titre": "X"}, "apparence": {}}), encoding="utf-8")
try:
    fichiers.read(v3); raise AssertionError("une carte V3 ne doit plus être lue")
except fichiers.FichierInvalide as e:
    assert "non reconnu" in str(e), e
assert not hasattr(ws, "import_legacy_deck") and not hasattr(ws, "convertir_extensions")
# export / import d'un deck
out = tmp / "d.yacmdeck"; assert ws.export_deck_file(out, "aucun") >= 1
assert fichiers.read(out)["genre"] == "deck" and ws.import_deck_file(out).is_dir()
print("ok extensions de fichiers")
