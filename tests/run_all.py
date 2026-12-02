"""Lanceur unique des tests :  python tests/run_all.py [motif]
Exécute chaque script de `tests/` (test_*.py, ui_*.py) et les deux comparaisons avec la V3.6 (`tools/warhammer_v36/`, nécessitent `ref_v36/`),
hors écran, un processus par script. Affiche OK / ÉCHEC / durée, puis le bilan ; code de sortie 1 s'il y a un échec.
Un motif (ex. `importeur`) ne lance que les scripts dont le nom le contient."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def main() -> int:
    motif = sys.argv[1] if len(sys.argv) > 1 else ""
    scripts = sorted((RACINE / "tests").glob("test_*.py")) + sorted((RACINE / "tests").glob("ui_*.py"))
    scripts += [RACINE / "tools" / "warhammer_v36" / n for n in ("p1_compare.py", "p4_compare.py")]
    scripts = [s for s in scripts if motif in s.name and s.exists()]
    # Les scripts créent des dossiers temporaires (copies de pack…) qu'ils ne retirent pas toujours : ils vont dans un dossier propre à cette exécution, effacé à la fin.
    tmp = tempfile.mkdtemp(prefix="yacm_tests_")
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "TMPDIR": tmp, "TEMP": tmp, "TMP": tmp}
    echecs, debut = [], time.time()
    try:
        echecs = _lancer(scripts, env, echecs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{len(scripts) - len(echecs)}/{len(scripts)} scripts réussis en {time.time() - debut:.0f} s" + (f" — échecs : {', '.join(echecs)}" if echecs else ""))
    return 1 if echecs else 0


def _lancer(scripts, env, echecs):
    for s in scripts:
        t = time.time()
        try:
            r = subprocess.run([sys.executable, str(s)], cwd=RACINE, env=env, capture_output=True, text=True, timeout=600)
            ok, sortie = r.returncode == 0, (r.stdout + r.stderr)
        except subprocess.TimeoutExpired:
            ok, sortie = False, "délai de 600 s dépassé"
        print(f"{'OK    ' if ok else 'ÉCHEC '} {s.name:<34} {time.time() - t:5.1f} s", flush=True)
        if not ok:
            echecs.append(s.name)
            print("\n".join("    " + l for l in sortie.strip().splitlines()[-8:]))
    return echecs


if __name__ == "__main__":
    sys.exit(main())
