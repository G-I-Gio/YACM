"""Un fichier .yacmcard / .yacmdeck n'embarque jamais de code compilé (__pycache__, .pyc) ni de fichier caché."""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yacm_engine.fichiers import _files_under

with tempfile.TemporaryDirectory() as t:
    r = Path(t)
    (r / "noeuds/n/__pycache__").mkdir(parents=True)
    (r / "noeuds/n/rendu.py").write_text("x = 1")
    (r / "noeuds/n/__pycache__/rendu.cpython-313.pyc").write_bytes(b"\0")
    (r / "noeuds/n/autre.pyc").write_bytes(b"\0")
    (r / ".cache").write_text("x")
    noms = sorted(str(p.relative_to(r)) for p in _files_under(r))
    assert noms == ["noeuds/n/rendu.py"], noms
print("ok test_embarque_sans_pyc")
