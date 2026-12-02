"""Fenêtre principale hors écran : création, édition, style, type, enregistrement, ouverture."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from yacm_app.ui import MainWindow, apply_theme  # noqa: E402
from yacm_app.workspace import Workspace  # noqa: E402

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
assert ws.pack and not ws.errors, ws.errors
apply_theme(app, tmp / "cache")
w = MainWindow(ws)
w.show()
app.processEvents()
print("panneaux :", len(w.panels.fws), "widgets ; styles :", list(ws.styles))
# édition du titre via le widget généré
titre = next(f for f in w.panels.fws if f.ctx.id == "titre" and f.kind == "champ")
titre.edit.setPlainText("BOULE DE FEU")
app.processEvents()
assert ws.card_title(w.card) == "BOULE DE FEU", ws.card_title(w.card)
w._do_render()
assert w.report is not None
print("rendu OK, éléments sélectionnables :", [i["key"] for i in w.report.items])
w.dirty = False
print("OK")

# --- suite : style, type, enregistrement, calques, annuler
from PySide6.QtCore import Qt  # noqa: E402

def fw(i, kind="champ"):
    return next(f for f in w.panels.fws if f.ctx.id == i and f.kind == kind)

w.dirty = False
w.action_new("tresor_donjon")
assert w.card["type"] == "tresor"
fw("titre").edit.setPlainText("MON TRÉSOR")
# restriction : widget perso
r = fw("restriction")
r.chk.setChecked(True)
r.chips["B"].setChecked(False)
app.processEvents()
assert ws.val(w.card, "restriction.actif") is True, w.card["valeurs"].get("restriction.actif")
assert ws.val(w.card, "restriction.restriction")["classes"] == ["E", "N", "S"], ws.val(w.card, "restriction.restriction")
# pastille
p = fw("pastille")
p.chk.setChecked(True)
p.edit.setText("300")
assert ws.val(w.card, "pastille.actif") is True and ws.val(w.card, "pastille.valeur") == "300"
# couleur / police / taille
t = fw("titre", "style")
print("widgets de style du titre :", [f.__class__.__name__ for f in w.panels.fws if f.ctx.id == "titre" and f.kind == "style"])
tl = next(f for f in w.panels.fws if f.ctx.id == "titre" and f.kind == "style" and f.__class__.__name__ == "TailleAuto")
tl.chk.setChecked(False)
tl.spin.setValue(50)
assert ws.val(w.card, "titre.taille") == 50
# calques : déplacement du titre
cal = ws.calques(w.card["type"])
print("calques :", list(cal))
g = w.geom_of("titre")
w.card["verrous"]["titre"] = False
w.set_geom("titre", g[0] + 10, g[1], g[2], g[3], 0)
assert ws.val(w.card, "titre.zone")[0] == round(g[0] + 10 - g[2] / 2)
w.commit()
# annuler
n = len(w.hist)
w.action_undo()
assert ws.val(w.card, "titre.zone")[0] != round(g[0] + 10 - g[2] / 2)
w.action_redo()
# enregistrer / rouvrir
proj = ws.create_project("Test")
ws.open_project(proj.name)
w.action_save()
f = w.path
assert f and f.exists(), f
c2 = ws.load_card(f)
assert ws.card_title(c2) == "MON TRÉSOR" and ws.val(c2, "pastille.valeur") == "300"
# style : différences et changement de style / de type
so = w.card["style_origine"]["id"]
diff = ws.style_diff(w.card)
print("modifs vs style :", {k: len(v) for k, v in diff.items() if v})
ws.apply_style(w.card, "tresor_objectif", {"fond", "couleurs", "polices", "tailles", "placement", "textes"}, False)
assert ws.card_title(w.card) == "MON TRÉSOR"
ws.convert_card(w.card, "evenement_donjon", None, False)
assert w.card["type"] == "evenement" and ws.card_title(w.card) == "MON TRÉSOR", (w.card["type"], ws.card_title(w.card))
w.sync_ui()
w._do_render()
print("après conversion : panneaux", len(w.panels.fws), "éléments", [i["key"] for i in w.report.items])
ws.convert_card(w.card, "tresor_classique", None, True)
assert ws.card_title(w.card) == "NOM DE LA CARTE", ws.card_title(w.card)
w.sync_ui()
img = w.grab()
img.save(str(Path(tempfile.gettempdir()) / "yacm_ui.png"))
print("OK 2 ->", Path(tempfile.gettempdir()) / "yacm_ui.png")
w.dirty = False

# --- ordre du deck conservé à l'enregistrement ; copie hors deck ; ouverture d'un fichier externe
w.dirty = False
proj = ws.create_project("Ordre")
ws.open_project(proj.name)
w.action_new("tresor_classique")
names = []
for t in ("A", "B", "C"):
    w.action_new("tresor_classique")
    ws.set_card_title(w.card, t)
    w.dirty = True
    w.action_save()
    names.append(w.path.name)
    import time; time.sleep(0.02)
assert [p.name for p in ws.card_files()] == names, ([p.name for p in ws.card_files()], names)
w.open_path(ws.project / names[0])
ws.set_card_title(w.card, "A modifiée")
w.dirty = True
w.action_save()
assert [p.name for p in ws.card_files()] == names, "la carte modifiée doit rester à sa place"
print("ordre conservé :", [ws.card_title(ws.load_card(p)) for p in ws.card_files()])
# copie hors deck
ext = tmp / "externe.yacmcard"
ws.write_copy(w.card, ext)
before = [p.name for p in ws.card_files()]
assert before == names and ext.exists()
# ouverture d'un fichier externe : nouvelle carte non enregistrée
c = ws.load_card(ext)
w._load_into_ui(c, None)
assert w.path is None
print("OK 3")
w.dirty = False

# l'ascenseur de la galerie ne remonte pas quand on clique une carte
for i in range(25):
    c = w.data.new_card()
    c["valeurs"]["titre.texte"] = f"CARTE {i}"
    w.data.save_card(c, w.data.project / f"s{i:02d}.yacmcard")
w.refresh_gallery()
app.processEvents()
sb = w.gallery.verticalScrollBar()
sb.setValue(sb.maximum())
app.processEvents()
pos = sb.value()
assert pos > 0
vis = w.gallery.itemAt(20, 20)           # une carte visible à l'écran, comme un clic de souris
w.open_path(Path(vis.data(Qt.UserRole)))
app.processEvents()
assert abs(sb.value() - pos) <= 2, (sb.value(), pos)
print("ascenseur conservé :", pos)
