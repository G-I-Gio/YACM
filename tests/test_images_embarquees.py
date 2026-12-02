"""Les images utilisées (importées par l'utilisateur ou du pack) voyagent dans le fichier, et le rendu est identique sans le pack installé."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from yacm_app.workspace import Workspace  # noqa: E402
from yacm_engine import Pack, fichiers, render_card  # noqa: E402

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
img = QImage(200, 200, QImage.Format_ARGB32)
img.fill(QColor("#ff00aa"))
src = tmp / "perso.png"
img.save(str(src))
rel = ws.import_image(src)
print("image importée :", rel)
c = ws.new_card("tresor_classique")
c["objets"].append({"id": "o1", "kind": "image", "fichier": rel, "x": 300, "y": 500, "echelle": 1.0, "rot": 0})
before = render_card(c, ws.pack)
for niveau in ("complet", "minimal"):
    f = tmp / f"c_{niveau}.yacmcard"
    ws.write_copy(c, f, niveau)
    names = fichiers.pack_files(ws.pack, niveau, [c])
    assert any(k.endswith(Path(rel).name) for k in names), (niveau, "image perso absente")
    pk = Pack(fichiers.extract_pack(f, tmp / f"x_{niveau}"))
    after = render_card(c, pk)
    assert before == after, niveau
    print(niveau, "OK :", len(names), "fichiers dans le pack embarqué")

# fiche de monstre avec pièce d'or : le pack minimal doit contenir le nœud réutilisé (piece_or) et rendre à l'identique
m = ws.new_card("bestiaire_degrade")
m["valeurs"]["monstres.monstres"][0].update(nom="Orque", **{"or": "30"})
m["valeurs"]["monstres.monstres"][0]["stats"].update(combat="3", pv="5")
f = tmp / "monstre_min.yacmcard"
ws.write_copy(m, f, "minimal")
pk = Pack(fichiers.extract_pack(f, tmp / "x_monstre"))
print(sorted(pk.nodes), pk.errors)
assert "piece_or" in pk.nodes
render_card(m, ws.pack); render_card(m, pk)
assert render_card(m, ws.pack) == render_card(m, pk)
print("monstre minimal OK")
