"""Lot 2 de l'audit : verrou d'instance, sauvegarde de secours + restauration, rotation du journal debug, objet libre mal formé."""
import os, sys, tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_app import ui, debug
from yacm_app.workspace import Workspace
from yacm_engine import render_card

tmp = Path(tempfile.mkdtemp())
ui.apply_theme(app, tmp / "cache")
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
reponse = {"v": QMessageBox.Yes}
QMessageBox.question = staticmethod(lambda *a, **k: reponse["v"])

# 1. verrou d'instance : la seconde instance ne purge pas le TEMP de la première
ws1 = Workspace(root=ROOT, user=tmp)
assert ws1.secours.principale
temoin = tmp / "TEMP" / "session-de-1"
temoin.mkdir(parents=True)
ws2 = Workspace(root=ROOT, user=tmp)
assert not ws2.secours.principale and temoin.is_dir(), "la 2e instance a purgé le TEMP de la 1re"
assert ws2.secours.ecrire({"x": 1}, "t", None, None) is False and ws2.secours.lire() is None      # secondaire : aucune sauvegarde
del ws2
ws1.secours.liberer()
ws3 = Workspace(root=ROOT, user=tmp)
assert ws3.secours.principale and not temoin.exists(), "après libération du verrou, le démarrage purge de nouveau le TEMP"

# 2. sauvegarde de secours : aucune écriture si la carte n'est pas modifiée ; copie si modifiée ; effacée si enregistrée
ws3.create_project("Essai")
ws3.open_project(next(p.name for p in (tmp / "PROJETS").iterdir()))
w = ui.MainWindow(ws3)
w.show()
w.sauvegarde_secours()
assert not ws3.secours.fichier.exists()
w.card["valeurs"]["titre.texte"] = "Carte perdue"
w.mark_dirty()
w.sauvegarde_secours()
d = ws3.secours.lire()
assert d and d["carte"]["valeurs"]["titre.texte"] == "Carte perdue" and d["deck"] and not list(ws3.secours.dossier.glob("*.tmp"))
w.dirty = False
w.sauvegarde_secours()
assert not ws3.secours.fichier.exists(), "carte enregistrée : la copie de secours doit disparaître"

# 3. arrêt anormal simulé : la copie reste, le démarrage suivant la propose, « Oui » la rouvre modifiée
w.card["valeurs"]["titre.texte"] = "Carte perdue"
w.mark_dirty()
w.sauvegarde_secours()
w.secours_timer.stop()
ws3.secours.liberer()                                    # le processus « meurt » sans fermeture normale
del w
ws4 = Workspace(root=ROOT, user=tmp)
w4 = ui.MainWindow(ws4)
w4.show()
app.processEvents()
for _ in range(5):
    app.processEvents()
assert w4.card["valeurs"]["titre.texte"] == "Carte perdue" and w4.dirty, "la carte n'a pas été restaurée"
assert not ws4.secours.fichier.exists(), "la copie est effacée une fois la question posée"
# 3b. « Non » : rien n'est rouvert
w4.dirty = True
w4.sauvegarde_secours()
w4.secours_timer.stop(); ws4.secours.liberer(); del w4
reponse["v"] = QMessageBox.No
ws5 = Workspace(root=ROOT, user=tmp)
w5 = ui.MainWindow(ws5)
for _ in range(5):
    app.processEvents()
assert w5.card["valeurs"].get("titre.texte") != "Carte perdue" and not ws5.secours.fichier.exists()
# 3c. fermeture normale : plus de copie
w5.mark_dirty(); w5.sauvegarde_secours(); assert ws5.secours.fichier.exists()
w5.dirty = False
w5.close()
assert not ws5.secours.fichier.exists()
# 3d. copie illisible : ignorée sans erreur
ws5.secours.dossier.mkdir(exist_ok=True)
ws5.secours.fichier.write_text("{pas du json", encoding="utf-8")
assert ws5.secours.lire() is None

# 4. rotation du journal debug
log = tmp / "debug.log"
log.write_text("a" * 100, encoding="utf-8")
j = debug._Journal(log, taille_max=1000)
assert log.read_text() == "a" * 100 and not (tmp / "debug.log.1").exists()
for _ in range(30):
    j.write("x" * 100 + "\n")
assert (tmp / "debug.log.1").exists() and log.stat().st_size <= 1100
for _ in range(60):
    j.write("y" * 100 + "\n")
assert (tmp / "debug.log.2").exists() and not (tmp / "debug.log.3").exists(), "trois fichiers au plus"
log.write_text("z" * 2000, encoding="utf-8")             # trop gros au démarrage : on tourne avant d'ouvrir
debug._Journal(log, taille_max=1000)
assert log.stat().st_size == 0 or log.read_text() == ""

# 5. objet libre mal formé : seul cet objet est ignoré, les autres sont dessinés, avertissement
ws = ws5
carte = ws.new_card()
bon = ws.make_text_object(carte)
bon["x"], bon["y"] = 100, 100
mauvais = {"id": "o9", "kind": "image", "nom": "cassé", "fichier": "x.png"}        # sans x ni y
carte["objets"] = [mauvais, bon]
img, rep = render_card(carte, ws.pack, with_report=True)
assert not img.isNull()
assert any("o9" in m and "ignoré" in m for m in rep.warnings), rep.warnings
assert any(it["key"] == "obj:" + bon["id"] for it in rep.items), "l'objet valide doit rester listé"
print("ui_secours OK")
