"""Première utilisation : la boîte de choix de langue liste les langues (sous leur propre nom, « beta » si non relue), présélectionne celle du système, et son choix est ce que APP.py enregistre."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.dialogs import LangueDialog, langue as mod
from yacm_app.workspace import Workspace
from yacm_engine import i18n

ws = Workspace(user=Path(tempfile.mkdtemp()))
assert "langue" not in ws.config()                        # installation neuve : la question sera posée

assert mod.langue_du_systeme(["fr", "en", "es"]) in ("fr", "en", "es")


class Fausse:                                              # langue du système simulée
    nom = "es_MX"

    @staticmethod
    def system():
        return Fausse()

    def name(self):
        return Fausse.nom


vrai, mod.QLocale = mod.QLocale, Fausse
try:
    assert mod.langue_du_systeme(["fr", "en", "es"]) == "es"          # fournie : retenue
    Fausse.nom = "ja_JP"
    assert mod.langue_du_systeme(["fr", "en", "es"]) == "en"          # inconnue : anglais
    assert mod.langue_du_systeme(["fr", "es"]) == "fr"                # pas d'anglais : la première
    Fausse.nom = "fr_FR"
    d = LangueDialog(ws.lang_dirs())
    assert d.code == "fr"
    noms = [d.liste.item(i).text() for i in range(d.liste.count())]
    assert noms[0] == "Français" and "English" in noms and any(n.startswith("Español") and n.endswith("(beta)") for n in noms), noms
    assert "(beta)" not in next(n for n in noms if n.startswith("English"))
    d.liste.setCurrentRow(noms.index("English"))
    assert d.code == "en"
finally:
    mod.QLocale = vrai

assert i18n.etat(ws.lang_dirs(), "fr") == "complete" and i18n.etat(ws.lang_dirs(), "en") == "complete" and i18n.etat(ws.lang_dirs(), "es") == "a_relire"
ws.set_config("langue", d.code)                           # ce que fait APP.py ensuite : la question n'est plus posée
assert ws.config()["langue"] == "en"
print("OK ui_premier_lancement")
