"""Robustesse aux données mal formées (audit du 27/12) : valeurs de carte d'un mauvais type, structure de carte corrompue, peintre Qt toujours terminé, compteurs et contours."""
import copy
import io
import contextlib
import os
import sys
import tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine.pack import Pack
from yacm_engine import styles as sty
from yacm_engine.graph import render_card
from yacm_engine.valeurs_typees import corrige
from yacm_engine.carte_saine import assainir
from yacm_engine.peintre import proteger
from yacm_app.spin_sur import SpinSur
from yacm_app.widgets_peinture import swatch_pixmap

# 1. contrôle de type d'une valeur d'entrée
assert corrige("NOMBRE", "12") == (12, True) and corrige("NOMBRE", "1.5") == (1.5, True)
assert corrige("NOMBRE", "abc")[1] is False and corrige("NOMBRE", float("nan"))[1] is False and corrige("NOMBRE", True)[1] is False
assert corrige("TEXTE", 5) == ("5", True) and corrige("TEXTE", [1])[1] is False and corrige("TEXTE", True)[1] is False
assert corrige("BOOL", 1)[1] and corrige("BOOL", "x")[1] is False and corrige("RECT", [0, 0, 5])[1] is False and corrige("RECT", [0, 0, 5, 5])[1]
assert corrige("PEINTURE", 3)[1] is False and corrige("ENREGISTREMENT", "x")[1] is False
assert corrige("NOMBRE", None) == (None, True) and corrige("ANY", object())[1] and corrige(None, 5)[1]

# 2. structure de carte corrompue : jamais d'exception, jamais de plantage (peintre terminé)
pk = Pack(ROOT / "PACKS" / "warhammer_quest")
base = sty.new_card(pk, "dos_sort")
assert assainir(base, pk) is base                                    # carte saine : la même
assert assainir("x") == {} and assainir(None) == {}
for cle in ("valeurs", "etats", "verrous", "objets", "langue", "type", "style_origine", "variante"):
    for junk in (None, -5, "x", [], [1], {"a": 1}, [{"a": 1}]):
        c = copy.deepcopy(base)
        c[cle] = junk
        with contextlib.redirect_stderr(io.StringIO()):
            img, rep = render_card(c, pk, scale=0.05, with_report=True)
        assert img.width() > 0 and not [w for w in rep.warnings if "erreur (" in w], (cle, junk, rep.warnings)
# valeurs mal typées : le défaut s'applique, la carte se dessine
for junk in (-5, "x", [], {}, None, True, float("nan"), "9" * 3000):
    c = copy.deepcopy(base)
    c["valeurs"].update({"titre.taille_max": junk, "titre.zone": junk, "titre.peinture": junk, "titre.gras": junk, "fond.fond": junk, "image_arriere.perso": junk,
                         "image_arriere.choix": junk, "titre.contour": junk})
    with contextlib.redirect_stderr(io.StringIO()):
        img, rep = render_card(c, pk, scale=0.05, with_report=True)
    assert not [w for w in rep.warnings if "erreur (" in w], (junk, rep.warnings)
nettoyee = assainir({**base, "valeurs": {**base["valeurs"], "titre.taille_max": "abc", "titre.taille_min": "40"}}, pk)
assert "titre.taille_max" not in nettoyee["valeurs"] and nettoyee["valeurs"]["titre.taille_min"] == 40

# 3. peintre toujours terminé même si le dessin échoue (sinon Qt plante à la destruction de l'image)
img = QImage(20, 20, QImage.Format_ARGB32)
p = QPainter(img)
try:
    proteger(p, lambda: 1 / 0)
except ZeroDivisionError:
    pass
assert not p.isActive()
del p, img
assert swatch_pixmap(-5).width() == 44 and swatch_pixmap({"type": "degrade", "stops": [1, {"pos": "x"}, {"pos": 0.5}]}).width() == 44 and swatch_pixmap("x").width() == 44

# 4. compteur entier : valeurs absurdes ramenées aux bornes
s = SpinSur(1, 200)
for v, att in ((1e99, 200), (-1e99, 1), (float("nan"), 1), ("x", 1), (None, 1), ("30", 30), (12.6, 13)):
    s.setValue(v)
    assert s.value() == att, (v, s.value())

# 5. contour mal formé dans l'interface, carte corrompue ouverte par la fenêtre
from yacm_app import ui
from yacm_app.workspace import Workspace
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "c")
w = ui.MainWindow(ws)
w.show()
w.action_new("dos_sort")
for junk in ({"ep": 5}, {"peinture": {"type": "couleur", "couleur": "#fff"}}, "x", 5, [1]):
    c = w.data._complete({**copy.deepcopy(w.card), "valeurs": {**w.card["valeurs"], "titre.contour": junk, "titre.taille_max": 1e99, "titre.police": {"a": 1}, "fond.fond": 7}})
    w.card = c
    w._loading = True
    w.panels.load(c)
    w._loading = False
print("OK test_robustesse_valeurs")
