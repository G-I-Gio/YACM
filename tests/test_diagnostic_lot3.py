"""Diagnostic, lot 3 : échantillonneur (changements d'état), durées d'actions, jalons de démarrage."""
import logging
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.diagnostic import echantillonneur as E, perf

# ---------------------------------------------------------------------------------------------------- fonctions pures
a = {"alimentation.source": "secteur", "fenetre.ecran": "VG249Q3A", "fenetre.echelle": 1.0, "alimentation.plan": "hautes performances", "cpu.gouverneur": None}
b = {"alimentation.source": "batterie", "fenetre.ecran": "2460G4", "fenetre.echelle": 1.0, "alimentation.plan": None, "cpu.gouverneur": "powersave"}
ch = E.changements(a, b)
assert ch == ["alimentation.source : secteur → batterie", "fenetre.ecran : VG249Q3A → 2460G4"], ch          # une lecture ratée (None) n'est pas un changement
assert E.changements(a, dict(a)) == [] and E.changements({}, a) == []
assert E.charge_cpu(1.0, 2.0, 5.0) == 20.0 and E.charge_cpu(None, 2.0, 5.0) is None and E.charge_cpu(2.0, 1.0, 5.0) == 0.0 and E.charge_cpu(1, 2, 0) is None
ligne = E.resume({"alimentation.source": "batterie", "alimentation.charge_pct": 87, "memoire.disponible_mo": 15000, "processus.memoire_mo": 227,
                  "fenetre.ecran": "X", "fenetre.echelle": 1.5, "fenetre.etat": "maximisee", "cpu.frequence_mhz": 2400}, 12.4, 3.2)
assert ligne == "batterie 87 % · mémoire libre 15000 Mo · YACM 227 Mo · CPU 12 % · fenêtre X ×1.5 maximisee · 2400 MHz · lecture 3 ms", ligne
assert "CPU ?" in E.resume({}, None, 0)

# ---------------------------------------------------------------------------------------------------- lecture réelle (ce système)
e = E.lire_systeme(lambda: None)
assert "processus.pid" in e and "_modules" not in e and "fenetre.ecran" not in e     # léger : sans la liste des modules
assert e["_durees"] and all(v >= 0 for v in e["_durees"].values())
if sys.platform.startswith("linux"):
    assert e.get("processus.memoire_mo") and e.get("memoire.disponible_mo")

# le « mode d'alimentation » (coûteux sous Windows) n'est relu qu'un échantillon sur MODE_TOUS_LES ; les autres fois, la dernière valeur est reprise
class FauxWindows:
    appels = 0
    def alimentation_source(): return {"alimentation.source": "secteur"}
    def alimentation_plan(): return {"alimentation.plan": "p"}
    def alimentation_mode():
        FauxWindows.appels += 1
        return {"alimentation.mode": "equilibre"}
E._lectures[0] = 0
E._dernier_mode.clear()
for _ in range(2 * E.MODE_TOUS_LES):
    lu = {}
    for f in E._alimentation(FauxWindows):
        lu.update(f())
    assert lu == {"alimentation.source": "secteur", "alimentation.plan": "p", "alimentation.mode": "equilibre"}
assert FauxWindows.appels == 2, FauxWindows.appels

# ---------------------------------------------------------------------------------------------------- minuteur : une ligne par échantillon, une par changement
class Capture(logging.Handler):
    def __init__(self): super().__init__(); self.lignes = []
    def emit(self, r): self.lignes.append(r.getMessage())
cap = Capture()
for nom in ("yacm.echantillon", "yacm.perf"):
    lg = logging.getLogger(nom); lg.addHandler(cap); lg.setLevel(logging.INFO)
lent = E.Echantillonneur(app, lambda: {"_durees": {"alimentation": 80.0, "memoire": 1.0}}, intervalle_ms=20)
E.LECTURE_LENTE_MS = -1
lent.tic()
E.LECTURE_LENTE_MS = 30.0
assert any(l.startswith("lecture lente : alimentation 80 ms · memoire 1 ms") for l in cap.lignes)
cap.lignes.clear()

suite = [{"alimentation.source": "secteur", "processus.temps_cpu_s": 1.0}, {"alimentation.source": "secteur", "processus.temps_cpu_s": 1.5},
         {"alimentation.source": "batterie", "processus.temps_cpu_s": 2.0}]
e1 = E.Echantillonneur(app, lambda: suite.pop(0), intervalle_ms=20)
for _ in range(3):
    e1.tic()
ech = [l for l in cap.lignes if l.startswith("échantillon")]
chg = [l for l in cap.lignes if l.startswith("changement")]
assert len(ech) == 3 and len(chg) == 1 and "secteur → batterie" in chg[0] and e1.nb == 3 and e1.nb_changements == 1
assert "3 échantillons" in e1.bilan() and "1 changement" in e1.bilan()
cap.lignes.clear()
e2 = E.Echantillonneur(app, lambda: {}, intervalle_ms=15)
e2.demarrer()
t = time.time()
while time.time() - t < 0.4:
    app.processEvents()
e2.arreter()
assert e2.nb >= 3, e2.nb
n = e2.nb
t = time.time()
while time.time() - t < 0.1:
    app.processEvents()
assert e2.nb == n                                                                       # arrêté : plus d'échantillon

# ---------------------------------------------------------------------------------------------------- actions et jalons : inertes hors diagnostic
os.environ["YACM_DIAG"] = "0"
cap.lignes.clear()
@perf.action("test")
def lente(self, x=1):
    time.sleep(0.03)
    return x + 1
assert lente(None) == 2 and lente(None, 5) == 6 and not cap.lignes
perf.jalon("jamais"); assert not cap.lignes
os.environ["YACM_DIAG"] = "1"
@perf.action("sans argument")
def sans(self):
    time.sleep(0.03)
    return "ok"
assert sans(None, False) == "ok"                                                         # « coché » d'un signal Qt : écarté, pas d'erreur
@perf.action("variable")
def variable(self, *a):
    return a
assert variable(None, 1, 2) == (1, 2)
@perf.action("rapide")
def rapide(self): return 1
rapide(None)
assert any(l.startswith("action : sans argument · ") for l in cap.lignes) and not any("rapide" in l for l in cap.lignes)
perf.jalon("A"); perf.jalon("A"); perf.jalon("B")
jal = [l for l in cap.lignes if l.startswith("démarrage")]
assert len(jal) == 2 and "A · +" in jal[0] and jal[1].startswith("démarrage : B"), jal
os.environ["YACM_DIAG"] = "0"
print("OK test_diagnostic_lot3")
