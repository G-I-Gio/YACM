"""Images de calque ajoutées par l'utilisateur : elles voyagent dans le fichier et reviennent à l'ouverture, SANS rien écrire dans la
bibliothèque (couche propre au fichier / au projet). Cartes (.yacmcard) et decks (.yacmdeck), pack complet et minimal."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import render_card

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u1")
img = QImage(200, 200, QImage.Format_ARGB32)
img.fill(QColor("#ff00aa"))
src = tmp / "perso.png"
img.save(str(src))
rel = ws.import_image(src)
ws.open_project(ws.create_project("D1").name)
c = ws.new_card("tresor_classique")
c["objets"].append(ws.make_image_object(c, rel))
before = render_card(c, ws.pack)
ws.save_card(c, ws.project / "a.yacmcard")

for niveau in ("complet", "minimal"):
    f = tmp / f"c_{niveau}.yacmcard"
    ws.write_copy(c, f, niveau)
    d = tmp / f"d_{niveau}.yacmdeck"
    ws.export_deck_file(d, niveau)
    for nom, fichier in (("carte", f), ("deck", d)):
        w2 = Workspace(user=tmp / f"u2_{niveau}_{nom}")          # autre machine : l'image n'existe pas
        lib = w2.overlay_dir(w2.pack.id) / "images"
        assert w2.image(rel) is None
        if nom == "carte":
            w2.start_card_session(fichier)
            card = w2.load_card(fichier)
        else:
            w2.start_deck_session(fichier)
            card = w2.load_card(w2.card_files()[0])
        assert w2.image(rel) is not None, (niveau, nom, "image absente de la session")
        assert not any(lib.rglob("*.png")), "la bibliothèque ne doit rien recevoir"
        assert render_card(card, w2.pack) == before, (niveau, nom)
        w2.end_session()
        assert w2.image(rel) is None, "session fermée : l'image disparaît avec elle"
        assert not any(p.is_dir() for p in (w2.user / "TEMP").iterdir()), "dossier temporaire à nettoyer"
        print(niveau, nom, "OK")
print("OK")
