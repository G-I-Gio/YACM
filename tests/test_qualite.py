"""Garde-fou de qualité (cliquet) : la dette connue ne peut que diminuer, et le nouveau code reste simple.
Seuils et base : tools/qualite.py, tests/qualite_base.json. Aucun import de l'interface dans le moteur ; pyflakes propre si disponible."""
import importlib.util, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools import qualite

erreurs = qualite.comparer(qualite.mesurer(), qualite.lire_base())
assert not erreurs, "\n" + "\n".join(erreurs[:30]) + (f"\n… et {len(erreurs) - 30} autres" if len(erreurs) > 30 else "") + \
    "\nSimplifiez le code ; si vous avez réduit la dette, relancez : python tools/qualite.py --ecrire"

if importlib.util.find_spec("pyflakes") is None:
    print("pyflakes absent : contrôle ignoré")
else:
    r = subprocess.run([sys.executable, "-m", "pyflakes", "yacm_engine", "yacm_app", "PACKS", "tools", "tests", "APP.py"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, "pyflakes :\n" + r.stdout[:3000]
print("OK test_qualite")
