"""Ouverture d'un fichier dont le pack embarqué diffère du pack installé (image corrigée dans une mise à jour du pack) :
« utiliser la version installée » montre les images du pack installé ; « utiliser le pack du fichier » celles du fichier.
Une image que le pack installé n'a pas (ajoutée au fichier) reste fournie par le fichier dans les deux cas."""
import hashlib, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QColor
from yacm_app.workspace import Workspace
from yacm_engine import Pack, fichiers

tmp = Path(tempfile.mkdtemp())
h = lambda p: hashlib.md5(Path(p).read_bytes()).hexdigest()
installe = tmp / "installe" / "cartes_classiques"; shutil.copytree(ROOT / "exemples" / "cartes_classiques", installe)
ancien = tmp / "ancien" / "cartes_classiques"; shutil.copytree(installe, ancien)
im = QImage(8, 8, QImage.Format_ARGB32); im.fill(QColor("#ff00ff")); im.save(str(ancien / "images" / "carreau_grand.png"))   # image « d'avant la mise à jour »
im.save(str(ancien / "images" / "extra_du_fichier.png"))                                                                 # image que le pack installé n'a pas
assert h(ancien / "images" / "carreau_grand.png") != h(installe / "images" / "carreau_grand.png")

def workspace():
    u = Path(tempfile.mkdtemp()); shutil.copytree(installe, u / "PACKS" / "cartes_classiques")
    ws = Workspace(user=u); ws.open_pack("cartes_classiques"); return ws
ws0 = workspace(); pk_ancien = Pack(ancien)
carte = ws0.new_card(next(iter(ws0.types)))
f = tmp / "d.yacmdeck"
fichiers.write_deck(f, {"nom": "D", "ordre": ["a.yacmcard"]}, {"a.yacmcard": carte}, pk_ancien, "complet")

for choix, image_attendue in (("installe", installe), ("embarque", ancien)):
    ws = workspace()
    ws.use_file_pack(f, choix); ws.start_deck_session(f)
    got = ws.pack.abspath("carreau_grand.png")
    assert h(got) == h(image_attendue / "images" / "carreau_grand.png"), (choix, got)
    assert ws.pack.abspath("extra_du_fichier.png").is_file(), (choix, "image du fichier introuvable")
    assert h(ws.pack.abspath("extra_du_fichier.png")) == h(ancien / "images" / "extra_du_fichier.png")
print("OK")
