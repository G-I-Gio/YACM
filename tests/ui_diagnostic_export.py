"""Aide › « Exporter un diagnostic… » et consentement de démarrage du mode diagnostic (fenêtres factices : on vérifie ce qui est décidé et écrit)."""
import json, os, sys, tempfile, zipfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QFileDialog
app = QApplication([])
from yacm_app import ui, diagnostic
from yacm_app.diagnostic import commandes, consentement, dialogues
from yacm_app.workspace import Workspace
from yacm_engine import i18n

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
i18n.setup(ws.lang_dirs(), "fr")
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("tresor_classique")
w.dirty = False

# le menu Aide propose l'export
tous = [a.text() for a in w.findChildren(type(w.act_about)) if a.text()]
assert "Exporter un diagnostic…" in tous

# vrai dialogue d'options : cases, aperçu
d = dialogues.DialogueExport(w, False)
assert not d.case_journal.isEnabled() and not d.case_journal.isChecked() and d.case_mesure.isChecked()
d.montrer_apercu("x")
assert d.apercu.toPlainText() == "x"
d2 = dialogues.DialogueExport(w, True)
assert d2.case_journal.isEnabled() and d2.case_journal.isChecked()
assert "lspci" in dialogues.texte_commandes(commandes.applicables("linux")) and "5 s" in dialogues.texte_commandes(commandes.applicables("linux"))

# export complet avec fenêtres factices
sortie = tmp / "diag.zip"
dialogues.DialogueExport.exec = lambda self: 1
questions = []
dialogues.demander_consentement = lambda parent, prevues: (questions.append(1), ("autorise", False))[1]
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(sortie), ""))
consentement.oublier_session()
w.action_exporter_diagnostic()
assert sortie.exists() and len(questions) <= 1
with zipfile.ZipFile(sortie) as z:
    noms = sorted(z.namelist())
    assert noms == ["rapport.json", "rapport.txt"], noms                    # pas de journal : pas lancé en mode debug
    donnees = json.loads(z.read("rapport.json"))["donnees"]
    assert donnees["performances"]["rendu_carte_essais"] >= 1 and donnees["performances"]["rendu_carte_ms"] is not None
    assert donnees["fenetre"]["taille"] and donnees["appli"]
    txt = z.read("rapport.txt").decode("utf-8")
    assert "performances.rendu_carte_ms" in txt and "consentement.commandes" in txt
if sys.platform.startswith("linux"):
    assert questions and [c["id"] for c in donnees["consentement"]["commandes"]] == ["lspci"]
w.dirty = False

# annuler la question : aucun fichier
sortie2 = tmp / "annule.zip"
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(sortie2), ""))
consentement.oublier_session()
dialogues.demander_consentement = lambda parent, prevues: ("annule", False)
w.action_exporter_diagnostic()
assert not sortie2.exists() or not sys.platform.startswith("linux")

# démarrage en mode diagnostic : « Annuler » quitte le mode, « Continuer sans » ne lance rien
os.environ["YACM_DIAG"] = "1"
consentement.oublier_session()
diagnostic.demarrer(app, ws)
assert os.environ["YACM_DIAG"] == ("0" if sys.platform.startswith(("linux", "win")) else "1")
os.environ["YACM_DIAG"] = "1"
consentement.oublier_session()
dialogues.demander_consentement = lambda parent, prevues: ("refuse", True)
lances = []
commandes.lancer = lambda c: lances.append(c) or {}
diagnostic.demarrer(app, ws)
assert not lances and os.environ["YACM_DIAG"] == "1"
if sys.platform.startswith(("linux", "win")):
    assert ws.config()[consentement.CLE_CONFIG]["choix"] == "refuse"
os.environ["YACM_DIAG"] = "0"
print("OK ui_diagnostic_export")
