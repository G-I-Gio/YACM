"""Mesures de performance du journal de debug : environnement journalisé, image lente journalisée une fois par quart de seconde, rien si rapide."""
import logging, os, sys, time
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["YACM_DIAG"] = "1"                                # les indicateurs ne tournent qu'en mode diagnostic
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QWidget
app = QApplication([])
from yacm_app.diagnostic import perf


class Capture(logging.Handler):
    def __init__(self):
        super().__init__(logging.INFO)
        self.lignes = []

    def emit(self, r):
        self.lignes.append(r.getMessage())


cap = Capture()
lg = logging.getLogger("yacm.perf")
lg.setLevel(logging.INFO)
lg.addHandler(cap)
perf.environnement(app)
assert any(l.startswith("machine :") for l in cap.lignes) and any(l.startswith("écran ") for l in cap.lignes), cap.lignes

cap.lignes.clear()
perf.image_lente(5.0, a=1)
assert not cap.lignes                                   # rapide : rien
perf.image_lente(200.0, rendu="150", echelle=1.0)
assert len(cap.lignes) == 1 and "image lente : 200 ms" in cap.lignes[0] and "rendu 150" in cap.lignes[0], cap.lignes
perf._dernier["t"] = 0.0
perf.image_lente(90.0)
perf.image_lente(90.0)                                  # trop proche de la précédente : ignorée
assert len(cap.lignes) == 2, cap.lignes


class Lent(QWidget):
    @perf.mesure("test")
    def paintEvent(self, _e):
        time.sleep(0.08)


perf._dernier["t"] = 0.0
cap.lignes.clear()
w = Lent()
w.resize(40, 30)
w.show()
w.grab()
app.processEvents()
assert any("etape test" in l for l in cap.lignes), cap.lignes
print("OK test_perf")

# cadence : une ligne de synthèse après 1 s d'activité, rien si seule la sonde de la boucle a tourné
cap.lignes.clear()
perf._cadence.update(t0=0.0, n={})
perf.compter("étape A", 10.0)
perf.compter("étape A", 30.0)
perf._cadence["t0"] -= 1.1
perf.compter("étape B", 5.0)
lig = [l for l in cap.lignes if l.startswith("cadence")]
assert len(lig) == 1 and "étape A" in lig[0] and "étape B" in lig[0] and "max 30" in lig[0], cap.lignes
cap.lignes.clear()
perf.compter("retard de la boucle", 3.0)
perf._cadence["t0"] -= 1.1
perf.compter("retard de la boucle", 3.0)
assert not [l for l in cap.lignes if l.startswith("cadence")], cap.lignes
perf.surveiller(app)
assert hasattr(app, "_sonde_boucle")
print("OK test_perf cadence")

# hors du mode diagnostic : tout est inerte (rien n'est compté, aucune sonde, aucune ligne)
os.environ["YACM_DIAG"] = "0"
assert not perf.actif()
cap.lignes.clear()
perf._cadence.update(t0=0.0, n={})
perf.compter("étape Z", 10.0)
perf.image_lente(500.0, a=1)
app2 = QApplication.instance()
app2._sonde_boucle = None
perf.surveiller(app2)
assert app2._sonde_boucle is None and not cap.lignes and perf._cadence["n"] == {}, (cap.lignes, perf._cadence)
w2 = Lent()
w2.resize(40, 30)
w2.show()
w2.grab()
assert not cap.lignes
print("OK test_perf inerte")
