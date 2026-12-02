"""À propos : numéro de version = horodatage AAAAMMJJ-HHMM écrit par tools/horodater.py (« dev » sans fichier VERSION), mention du code écrit par IA sous contrôle humain."""
import os, re, subprocess, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_app import ui, version as vmod
from yacm_app.workspace import Workspace

# horodateur : format et écriture dans le dossier demandé
with tempfile.TemporaryDirectory() as t:
    sortie = subprocess.run([sys.executable, str(ROOT / "tools/horodater.py"), t], capture_output=True, text=True, check=True).stdout.strip()
    assert re.fullmatch(r"\d{8}-\d{4}", sortie), sortie
    assert (Path(t) / "VERSION").read_text().strip() == sortie
    # lecture : valeur valide, absente, absurde
    vmod.ROOT = Path(t); assert vmod.version() == sortie
    (Path(t) / "VERSION").write_text("x y <script>"); assert vmod.version() == "dev"
    (Path(t) / "VERSION").unlink(); assert vmod.version() == "dev"
vmod.ROOT = ROOT

# la boîte « À propos » : version, pack, mention IA
tmp = Path(tempfile.mkdtemp()); ws = Workspace(user=tmp); ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
vus = []
QMessageBox.exec = lambda self: vus.append((self.text(), self.informativeText(), self.windowTitle())) or 0
w.action_about()
texte, info, titre = vus[0]
assert "YACM" in texte and "Version" in texte and ws.pack.manifest["version"] in info
assert "intelligence artificielle" in info and "supervision humaine" in info and "contrôlées par un humain" in info
print("OK a_propos")
