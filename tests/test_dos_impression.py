"""Impression, lot 2 : sources de dos (projet, dossier de PNG), appariement, quantités, séquence de tirage."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QImage
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_app import dos_impression as di

# appariement
assert di.apparier(5, 0) == {"dos": [None] * 5, "auto": True}
assert di.apparier(3, 1) == {"dos": [0, 0, 0], "auto": True}
assert di.apparier(3, 3) == {"dos": [0, 1, 2], "auto": True}
assert di.apparier(3, 2) == {"dos": [0, 0, 0], "auto": False}
assert sorted(["carte10.png", "carte2.png", "Carte1.png"], key=di.cle_naturelle) == ["Carte1.png", "carte2.png", "carte10.png"]

# quantités (1 par défaut, non écrite ; 0 permis)
d = {}
di.fixer_quantite(d, "a.yacmcard", 3); di.fixer_quantite(d, "b.yacmcard", 0)
assert di.quantite(d, "a.yacmcard") == 3 and di.quantite(d, "b.yacmcard") == 0 and di.quantite(d, "c.yacmcard") == 1
di.fixer_quantite(d, "a.yacmcard", 1); di.fixer_quantite(d, "b.yacmcard", 1)
assert d == {}, d
assert di.quantites({"impression": {"quantites": {"x": "2", "y": True, "z": -1, "w": 2}}}) == {"w": 2}

# séquence
cartes = ["A", "B", "C"]
assert di.sequence(cartes, [0, 1, None]) == [("A", 0), ("B", 1), ("C", None)]
assert di.sequence(cartes, [0, 0, 0], [2, 0, 1], [True, True, True]) == [("A", 0), ("A", 0), ("C", 0)]
assert di.sequence(cartes, [0, 1, 2], None, [True, False, True]) == [("A", 0), ("C", 2)]

# sources : projets du pack et dossier de PNG
ws = Workspace(user=tempfile.mkdtemp())
def projet(nom, styles):
    p = ws.create_project(nom); ws.open_project(p.name)
    for i, st in enumerate(styles):
        ws.save_card(ws.new_card(st), p / f"carte{i + 1}.yacmcard")
    return p
pa = projet("Recto", ["tresor_classique", "evenement_simple", "evenement_donjon"])
pb = projet("Dos", ["dos_simple_donjon", "dos_simple_catacombes"])
ws.open_project(pa.name)
assert [p.name for p in di.cartes_du_projet(ws)] == ["carte1.yacmcard", "carte2.yacmcard", "carte3.yacmcard"]
dp = di.dos_depuis_projet(ws, pb.name)
assert [x["nom"] for x in dp] == ["carte1", "carte2"] and all(x["genre"] == "carte" for x in dp)
assert [p.name for p in di.cartes_du_projet(ws, pa.name)] == [p.name for p in di.cartes_du_projet(ws)]
ws.open_project(pb.name)
assert [x["nom"] for x in di.dos_depuis_projet(ws, pa.name)] == ["carte1", "carte2", "carte3"], "un autre projet que l'actif"
ws.open_project(pa.name)

dossier = Path(tempfile.mkdtemp())
for n, col in (("dos10.png", "#102030"), ("dos2.png", "#aa0000"), ("lisez.txt", "#000000")):
    im = QImage(768, 1146, QImage.Format_RGB32); im.fill(QColor(col)); im.save(str(dossier / n)) if n.endswith(".png") else (dossier / n).write_text("x")
dd = di.dos_depuis_dossier(dossier)
assert [x["nom"] for x in dd] == ["dos2", "dos10"] and di.dos_depuis_dossier(dossier / "absent") == []

# images de dos : PNG (amené à la carte + fond perdu) et carte d'un autre projet ; mêmes dimensions que le recto
pk = ws.pack
from yacm_engine import impression as imp
recto, pl = imp.rendre_pour_impression(ws.load_card(di.cartes_du_projet(ws)[0]), pk)
for dos in (dd[0], dp[0]):
    img, pl2 = di.image_dos(dos, ws, pk)
    assert (img.width(), img.height()) == (recto.width(), recto.height()) == pl["total"] and pl2["total"] == pl["total"]
img, _ = di.image_dos(dd[0], ws, pk)
c = img.pixelColor(img.width() // 2, img.height() // 2); assert (c.red(), c.green(), c.blue()) == (0xaa, 0, 0)
c = img.pixelColor(3, 3); assert (c.red(), c.green(), c.blue())[0] > 0x8f, "fond perdu pris sur les bords du PNG"
img, _ = di.image_dos(dd[1], ws, pk, taille_mm=(63, 88), fond_perdu_mm=3, dpi=150)
assert (img.width(), img.height()) == imp.plan(pk.format, (63, 88), 3, 150)["total"]
bad = dossier / "casse.png"; bad.write_bytes(b"pas une image")
try:
    di.image_dos({"nom": "x", "genre": "png", "ref": bad}, ws, pk); raise SystemExit("devait échouer")
except ValueError:
    pass
print("OK")
