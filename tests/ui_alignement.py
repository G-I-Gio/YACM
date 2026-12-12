"""Alignement (onglet Calques) : six boutons sur la carte ou sur un autre élément, objets libres comme champs du modèle, verrou, historique."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine import alignement as al
from yacm_app import ui
from yacm_app.workspace import Workspace

# -- géométrie pure
assert al.boite(100, 50, 40, 20, 0) == (80, 40, 40, 20)
x, y, w, h = al.boite(100, 50, 40, 20, 90)
assert abs(w - 20) < 1e-9 and abs(h - 40) < 1e-9 and abs(x - 90) < 1e-9 and abs(y - 30) < 1e-9
ref = (0, 0, 780, 1230)
b = (80, 40, 40, 20)
assert al.decalage("gauche", b, ref) == (-80, 0)
assert al.decalage("droite", b, ref) == (660, 0)
assert al.decalage("centre", b, ref) == (290, 0)
assert al.decalage("haut", b, ref) == (0, -40)
assert al.decalage("bas", b, ref) == (0, 1170)
assert al.decalage("milieu", b, ref) == (0, 565)
try:
    al.decalage("diagonale", b, ref)
    raise SystemExit("mode inconnu accepté")
except ValueError:
    pass

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("tresor_classique")
W, H = w.data.format_of(w.card.get("type"))
t1, t2 = ws.make_text_object(w.card), ws.make_text_object(w.card)
t1["id"], t2["id"] = "t1", "t2"
t1.update(x=200.0, y=300.0, l=100, h=60)
t2.update(x=500.0, y=700.0, l=200, h=80)
w.card["objets"] = [t1, t2]
w.commit()
w.refresh_layers()
objet = lambda i: next(o for o in w.card["objets"] if o["id"] == i)

# rien de sélectionné : boutons grisés
w.select(None)
assert all(not b.isEnabled() for b in w.b_align.values())
assert w.cb_align_ref.currentData() == ""

# sur la carte
w.select("obj:t1")
assert all(b.isEnabled() for b in w.b_align.values())
refs = [w.cb_align_ref.itemData(i) for i in range(w.cb_align_ref.count())]
assert refs[0] == "" and "obj:t2" in refs and "obj:t1" not in refs, refs
box = lambda k: al.boite(*w.geom_of(k))
w._aligner("gauche"); assert abs(box("obj:t1")[0]) < 0.1 and w.card["objets"][0]["y"] == 300.0
w._aligner("droite"); b1 = box("obj:t1"); assert abs(b1[0] + b1[2] - W) < 0.1
w._aligner("centre"); b1 = box("obj:t1"); assert abs(b1[0] + b1[2] / 2 - W / 2) < 0.1
w._aligner("haut"); assert abs(box("obj:t1")[1]) < 0.1
w._aligner("bas"); b1 = box("obj:t1"); assert abs(b1[1] + b1[3] - H) < 0.1
w._aligner("milieu"); b1 = box("obj:t1"); assert abs(b1[1] + b1[3] / 2 - H / 2) < 0.1
assert w.card["objets"][0]["l"] == 100 and w.card["objets"][0]["h"] == 60           # taille inchangée

# élément tourné : on aligne sa boîte englobante
objet("t1")["rot"] = 90
w._aligner("gauche")
assert abs(box("obj:t1")[0]) < 0.1 and objet("t1")["rot"] == 90

# sur un autre élément
w.select("obj:t1")
w.cb_align_ref.setCurrentIndex(w.cb_align_ref.findData("obj:t2"))
w._aligner("droite")
b1, b2 = box("obj:t1"), box("obj:t2")
assert abs((b1[0] + b1[2]) - (b2[0] + b2[2])) < 0.1
w._aligner("haut")
assert abs(box("obj:t1")[1] - box("obj:t2")[1]) < 0.1
assert w.cb_align_ref.currentData() == "obj:t2"                         # la référence reste choisie

# un seul pas d'historique par alignement, annulable
n = len(w.hist)
w.cb_align_ref.setCurrentIndex(0)
w._aligner("gauche")
assert len(w.hist) == n + 1, (n, len(w.hist))
w.action_undo()
assert box("obj:t1")[0] > 1

# déjà aligné : aucun nouveau pas d'historique
w.select("obj:t2"); w._aligner("gauche"); n = len(w.hist); w._aligner("gauche")
assert len(w.hist) == n

# la liste des références n'est pas reconstruite si elle n'a pas changé (un menu ouvert n'est pas perturbé)
w.select("obj:t1"); w.cb_align_ref.setCurrentIndex(w.cb_align_ref.findData("obj:t2"))
w.refresh_props(); w.refresh_props()
assert w.cb_align_ref.currentData() == "obj:t2"
# sur un calque du modèle (titre) comme référence
w.cb_align_ref.setCurrentIndex(w.cb_align_ref.findData("titre"))
w._aligner("gauche"); assert abs(box("obj:t1")[0] - al.boite(*w.geom_of("titre"))[0]) < 0.1
w.cb_align_ref.setCurrentIndex(0)

# verrou : boutons grisés, action sans effet
objet("t2")["verrou"] = True
w.refresh_layers(); w.select("obj:t2")
assert all(not b.isEnabled() for b in w.b_align.values()) and "verrouillé" in w.lbl_align_info.text() and not w.lbl_align_info.isHidden()
x0 = objet("t2")["x"]; w._aligner("droite"); assert objet("t2")["x"] == x0

# champ du modèle (calque avec zone) : déplacé, déverrouillé
cal = next((k for k, c in w.data.calques(w.card.get("type")).items() if not c.get("point") and w.geom_of(k)), None)
assert cal, "aucun calque à zone"
w.card["verrous"][cal] = False
w.refresh_layers(); w.select(cal)
assert all(b.isEnabled() for b in w.b_align.values())
g0 = w.geom_of(cal)
w._aligner("gauche")
g1 = w.geom_of(cal)
assert abs(al.boite(*g1)[0]) <= 1 and g1[2:] == g0[2:], (g0, g1)       # taille inchangée, bord à gauche (arrondi du modèle : 1 px)

# calque sans position (fond) : boutons grisés
w.select("fond")
assert all(not b.isEnabled() for b in w.b_align.values())
print("OK ui_alignement")
