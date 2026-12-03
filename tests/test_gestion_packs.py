"""Packs installés : export en archive (réimportable), suppression d'un pack installé (données gardées ou supprimées), refus du pack ouvert, du pack livré et d'un inconnu."""
import json, os, shutil, sys, tempfile, zipfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import gestion_packs as gp

tmp = Path(tempfile.mkdtemp())
(tmp / "PACKS").mkdir()
shutil.copytree(ROOT / "exemples" / "cartes_classiques", tmp / "PACKS" / "cartes_classiques")
ws = Workspace(user=tmp)
ws.open_pack("cartes_classiques")

# --- export : archive relue par l'import
z = ws.export_pack("cartes_classiques", tmp / "sortie" / "cc.zip")
with zipfile.ZipFile(z) as zf:
    noms = zf.namelist()
assert "cartes_classiques/pack.json" in noms and not any("__pycache__" in n for n in noms), noms[:5]
try: ws.export_pack("inconnu", tmp / "x.zip"); raise SystemExit("pack inconnu : refus attendu")
except ValueError: pass
ws2 = Workspace(user=Path(tempfile.mkdtemp()))
assert ws2.install_pack(z) == "cartes_classiques" and "cartes_classiques" in ws2.available_packs()

# --- suppression : le pack ouvert, un pack livré ou inconnu sont refusés
try: ws2.pack = ws.pack; ws2.delete_pack("cartes_classiques"); raise SystemExit("pack ouvert : refus attendu")
except ValueError: pass
ws2.pack = None
for refus in ("inconnu", "../x", ""):
    try: ws2.delete_pack(refus); raise SystemExit("refus attendu : " + refus)
    except ValueError: pass
(ws2.user / "DONNEES" / "cartes_classiques" / "types").mkdir(parents=True, exist_ok=True)
(ws2.user / "DONNEES" / "cartes_classiques" / "types" / "t.json").write_text("{}", encoding="utf-8")
assert gp.donnees(ws2.user, "cartes_classiques") > 0
r = ws2.delete_pack("cartes_classiques")                                              # données gardées par défaut
assert r == {"livre": False, "donnees": False} and "cartes_classiques" not in ws2.available_packs() and (ws2.user / "DONNEES" / "cartes_classiques" / "types" / "t.json").is_file(), r
assert ws2.install_pack(z) == "cartes_classiques"
r = ws2.delete_pack("cartes_classiques", avec_donnees=True)
assert r["donnees"] and not (ws2.user / "DONNEES" / "cartes_classiques").exists()

# --- un pack livré du même nom reprend la place
ws3 = Workspace(user=Path(tempfile.mkdtemp()))
livre = ws3.root / "PACKS"
nom_livre = next(p.name for p in livre.iterdir() if (p / "pack.json").is_file())
pid = json.loads((livre / nom_livre / "pack.json").read_text(encoding="utf-8"))["id"]
ws3.install_pack(livre / nom_livre, replace=True)
ws3.pack = None
r = ws3.delete_pack(pid)
assert r["livre"] and pid in ws3.available_packs()

# --- boîte de dialogue : boutons selon le pack choisi
from yacm_app.dialogs.fichier_pack import PackDialog
d = PackDialog(ws, None, au_demarrage=False)
assert d.b_exp.isEnabled() and not d.b_sup.isEnabled() and d.b_sup.toolTip()          # le pack ouvert ne se supprime pas
print("OK")
