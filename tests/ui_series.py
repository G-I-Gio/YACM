"""Interface des séries : dialogue des lignes, génération, modification d'une carte (toutes / seule, rappel de session), réalignement, export."""
import os, sys, tempfile
from PySide6.QtGui import QAction
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QFileDialog
app = QApplication([])
from yacm_app import ui, dialogs
from yacm_app.dialogs import SerieDialog, SeriePorteeDialog
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("dos_valeur_catacombes")
ws.create_project("Dos"); ws.open_project("dos")

# dialogue : lignes ajustables, aperçu
d = SerieDialog(ws, w.card)
assert len(d.lignes) == 4 and d._plan and len(d._plan["cartes"]) == 36 and d.b_ok.isEnabled()
d._add(); assert len(d.lignes) == 5 and d.lignes[4]["valeurs"]["partie"] == "PARTIE 4"
d._edits[1]["valeur"].setText("D13;D21"); d._edits[2]["valeur"].setText("D13")
assert len(d._plan["cartes"]) == 39 and [x["fichier"] for x in d._plan["cartes"]][-3:] == ["D13_PART_1", "D21_PART_1", "D13_PART_2"]
d._edits[1]["valeur"].setText("D99"); assert not d.b_ok.isEnabled() and "⚠" in d.info.text()
d._remove(4); d._edits[1]["valeur"].setText("D13;D21"); assert d.b_ok.isEnabled() and len(d.lignes) == 4
d.nom.setText("Bestiaire catacombes")

# génération (le dialogue est piloté sans le montrer)
dialogs.SerieDialog.exec = lambda self: 1
res = ws.generate_series(w.card, d.lignes, d.nom_serie(), d.orphelines)
assert res["creees"] == 39
w.refresh_gallery()
f = next(p for p in ws.card_files() if p.stem == "d13_partie_1")
w.open_path(f)
assert w.card["serie"]["fichier"] == "D13_PART_1" and w.card["valeurs"]["partie.actif"] is True

# modification + enregistrement : dialogue de portée, mémoire de session
asked = []
def fake(self):
    asked.append(1); self.choice = "seule"; self.chk.setChecked(True); return 1
SeriePorteeDialog.exec = fake
w.card["valeurs"]["niveau.texte"] = "NIVEAU 7"; w.dirty = True
assert w.action_save() and asked == [1] and ws.serie_portee == "seule"
assert ws.load_card(f)["serie"]["ecarts"] == ["valeurs:niveau.texte"]
w.card["valeurs"]["titre.texte"] = "AUTRE"; w.dirty = True
assert w.action_save() and asked == [1], "plus de question pour cette session"      # mémorisé : « seule »
assert set(ws.load_card(f)["serie"]["ecarts"]) == {"valeurs:niveau.texte", "valeurs:titre.texte"}
ws.serie_portee = "toutes"
w.open_path(next(p for p in ws.card_files() if p.stem == "d11"))
w.card["valeurs"]["niveau.texte"] = "NIVEAU 3"; w.dirty = True
assert w.action_save()
assert ws.load_card(next(p for p in ws.card_files() if p.stem == "d21_partie_1"))["valeurs"]["niveau.texte"] == "NIVEAU 3"
assert ws.load_card(f)["valeurs"]["niveau.texte"] == "NIVEAU 7", "réglage propre protégé"
ws.open_project("dos"); assert ws.serie_portee is None, "mémoire remise à zéro à l'ouverture d'un deck"
# réalignement
w.open_path(f); w.action_realign_series()
assert w.card["valeurs"]["niveau.texte"] == "NIVEAU 3" and w.card["serie"]["ecarts"] == [] and w.dirty
# export
out = tmp / "png"; out.mkdir()
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(out))
w.action_export_series()
names = sorted(p.name for p in out.glob("*.png")); assert len(names) == 39 and "D13_PART_1.png" in names and "D66.png" in names
from PySide6.QtGui import QImage
im = QImage(str(out / "D11.png")); assert (im.width(), im.height()) == (780, 1230)
print("OK")

# widget de contour (onglet Style)
from yacm_app.interface import Contour
w.dirty = False
w.action_new("dos_simple_catacombes")
fws = [x for x in w.panels.fws if isinstance(x, Contour) and x.ctx.id == "titre"]
assert len(fws) == 1
cw = fws[0]
cw.chk.setChecked(False); assert w.card["valeurs"]["titre.contour"] is None
cw.chk.setChecked(True); assert w.card["valeurs"]["titre.contour"] == {"ep": 10, "peinture": {"type": "couleur", "couleur": "#000000"}}
cw.spin.setValue(14); cw.btn._emit({"type": "texte"})
assert w.card["valeurs"]["titre.contour"] == {"ep": 14, "peinture": {"type": "texte"}}
print("OK contour UI")

# bloc « Série » (onglet Contenu), pastilles
w.dirty = False
w.action_new("dos_valeur_catacombes")
assert w.serie_box.isVisibleTo(w) and "ne fait pas partie" in w.serie_box.lbl.text() and not w.serie_box.row_w.isVisibleTo(w.serie_box)
w.action_new("dos_simple_catacombes"); assert not w.serie_box.isVisibleTo(w)
w.open_path(f)                           # d13_partie_1 : a des écarts (NIVEAU 7)
assert w.serie_box.isVisibleTo(w) and "39 carte" in w.serie_box.lbl.text() and w.serie_box.row_w.isVisibleTo(w.serie_box)
assert w.serie_box.ecarts_w.isVisibleTo(w.serie_box) and "propre" in w.serie_box.lbl_ecarts.text()
assert w._serie_badge(w.card) == "ecart"
nv = next(x for x in w.panels.fws if x.ctx.path() == "niveau.texte")
assert ("◆" in nv.own_label.text()) if nv.own_label is not None else nv._dot.isVisibleTo(nv.widget)
w.action_release_series("valeurs:niveau.texte")
assert w.card["valeurs"]["niveau.texte"] == "NIVEAU 3" and "valeurs:niveau.texte" not in w.card["serie"]["ecarts"]
assert not [m for m in w.findChildren(QAction) if "Série" in m.text()], "le menu Fichier n'est plus surchargé"
ws.serie_portee = "seule"; w.serie_box.refresh(); assert w.serie_box.portee_w.isVisibleTo(w.serie_box)
w.serie_box._reset_portee(); assert ws.serie_portee is None
print("OK série box")

# génération sans deck ouvert : nouveau deck TEMPORAIRE (rien dans PROJETS), importé seulement à l'enregistrement
from PySide6.QtWidgets import QInputDialog
w.dirty = False
w.data.close_project(); w.action_new("dos_valeur_catacombes")
projets_avant = sorted(p.name for p in (tmp / "PROJETS").iterdir())
QInputDialog.getText = staticmethod(lambda *a, **k: ("Dos temporaire", True))
w.action_series()
assert ws.session and ws.session["kind"] == "deck" and ws.session.get("nouveau") and ws.project == Path(ws.session["dir"])
assert len(ws.card_files()) == 36 and ws.session_modified()
assert sorted(p.name for p in (tmp / "PROJETS").iterdir()) == projets_avant, "rien n'a été créé dans les projets"
print("OK série temporaire")
