"""Test d'installation (tools/verifier_installation.py) : tout passe sur cette machine, le rapport est écrit, et un écart réel est bien détecté."""
import os, subprocess, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QImage, QPainter
app = QApplication.instance() or QApplication([])
import verifier_installation as vi

# mesure : images identiques = 0, un carré franchement différent = écart détecté, verdicts aux seuils
a = QImage(192, 288, QImage.Format_RGB32); a.fill(QColor("#336699"))
assert vi.ecart(a, a) == (0.0, 0.0)
b = QImage(a); p = QPainter(b); p.fillRect(0, 0, 192, 40, QColor("#ffffff")); p.end()
moy, forts = vi.ecart(a, b)
assert forts > 0.1 and vi.verdict_ecart(moy, forts) == "ÉCHEC", (moy, forts)
assert vi.verdict_ecart(1.0, 0.001) == "OK" and vi.verdict_ecart(2.2, 0.018) == "OK" and vi.verdict_ecart(3.0, 0.01) == "ATTENTION" and vi.verdict_ecart(6.0, 0.0) == "ÉCHEC"
assert vi.reduire(QImage(768, 1152, QImage.Format_RGB32)).size().width() == 192

# exécution réelle (processus séparé, comme le .bat) avec dossier de données temporaire
with tempfile.TemporaryDirectory() as tmp:
    env = dict(os.environ, YACM_USERDATA=tmp)
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "verifier_installation.py")], env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-1500:] + r.stderr[-500:]
    rapport = (Path(tmp) / "RAPPORT_INSTALLATION.txt").read_text(encoding="utf-8")
    assert "RÉSULTAT" in rapport and "ÉCHEC" not in rapport.replace("0 échec", ""), rapport[-800:]
    for titre in ("Versions", "Packs", "Polices", "Rendu des cartes", "Enregistrement", "Export PDF"):
        assert titre in rapport, titre

# un contrôle qui plante devient un échec lisible, pas un plantage
rap = vi.Rapport()
rap.controle("test", lambda: 1 / 0)
assert rap.compte["ÉCHEC"] == 1 and "ZeroDivisionError" in rap.lignes[-1]
# le .bat existe et appelle le script
bat = (ROOT / "TESTER_INSTALLATION.bat").read_bytes().decode("ascii")
assert "verifier_installation.py" in bat and "\r\n" in bat
print("OK")
