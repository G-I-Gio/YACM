"""Avertissement « code Python d'un pack externe » : choix Autoriser / Ouvrir sans exécuter / Annuler, acceptation des risques, réinitialisation."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_app import ui, dialogs
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
assert ws.code_needs_decision() is None and w._decide_code("test") is True        # pack livré : aucune question

src = tmp / "wq_ext"
shutil.copytree(ROOT / "PACKS" / "warhammer_quest", src, ignore=shutil.ignore_patterns("exemples", "__pycache__"))
m = json.loads((src / "pack.json").read_text(encoding="utf-8")); m["id"], m["version"] = "wq_ext", "5.0"
(src / "pack.json").write_text(json.dumps(m), encoding="utf-8")
ws.install_pack(src, replace=True)

asked = []
def fake(choice, all_packs=False):
    def _exec(self):
        asked.append((self.windowTitle(), [self.b_ok.text()]))
        self.choice, self.all_packs = choice, all_packs
        return 1
    return _exec
orig_exec = dialogs.CodeWarningDialog.exec

def scenario(choice, cancelable, all_packs=False):
    ws.revoke_code_trust()
    ws.open_pack("wq_ext")
    assert not ws.pack.allow_code and ws.code_needs_decision()
    dialogs.CodeWarningDialog.exec = fake(choice, all_packs)
    asked.clear()
    r = w._decide_code("test", cancelable=cancelable)
    return r

# Ouvrir sans exécuter : le pack reste actif, code bloqué, plus de question dans la session
assert scenario("sans_code", True) is True and not ws.pack.allow_code and ws.code_needs_decision() is None and len(asked) == 1
# le rendu fonctionne quand même, avec avertissement
from yacm_engine import render_card
_, rep = render_card(ws.new_card("monstre_parchemin"), ws.pack, with_report=True)
assert any("autoris" in x for x in rep.warnings)
# Annuler (fichier) : False ; le pack n'est pas autorisé
assert scenario("annuler", True) is False and not ws.pack.allow_code
# Autoriser : mémorisé pour ce pack seulement
assert scenario("autoriser", False) is True and ws.pack.allow_code
assert ws.confiance.approved_hash("pack", "wq_ext") and not ws.confiance.tous_les_packs
ws.open_pack("wq_ext"); assert ws.pack.allow_code and ws.code_needs_decision() is None      # plus de question
# J'accepte les risques : valable pour tous les packs externes
assert scenario("autoriser", False, all_packs=True) is True and ws.confiance.tous_les_packs is True
ws.open_pack("wq_ext"); assert ws.pack.allow_code
# Réinitialiser les autorisations (menu Fichier)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
dialogs.CodeWarningDialog.exec = fake("sans_code")
w.action_revoke_code()
assert not ws.confiance.tous_les_packs and not ws.confiance.approved_hash("pack", "wq_ext") and not ws.pack.allow_code

# La vraie boîte : « J'accepte les risques » demande une seconde confirmation explicite
dialogs.CodeWarningDialog.exec = orig_exec
info = ws.code_info(ws.pack.dir, "wq_ext")
d = dialogs.CodeWarningDialog(info, "Pack", "5.0", "fichier", True)
d.chk.setChecked(True)
assert "risques" in d.b_ok.text()
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.No)
d.b_ok.click()
assert d.choice == "annuler" and not d.all_packs, "refus de la seconde confirmation : rien n'est accordé"
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Yes)
d.b_ok.click()
assert d.choice == "autoriser" and d.all_packs
d2 = dialogs.CodeWarningDialog(info, "Pack", "5.0", "fichier", False)
d2.reject()
assert d2.choice == "sans_code", "fermer la fenêtre n'autorise jamais le code"
d3 = dialogs.CodeWarningDialog(dict(info, change=True), "Pack", "5.0", "fichier", True)
assert d3.chk.isChecked() is False
print("OK")
