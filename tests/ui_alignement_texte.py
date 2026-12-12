"""Alignement du texte d'un élément créé par recette : réglage dans l'onglet Style, valeur dans la carte, rendu."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
from yacm_engine.uimodel import instances

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
nid = ws.dupliquer_type("equipement", "Essai alignement")
eid = ws.ajouter_element(nid, "texte_libre", {"nom": "Légende"})
inst = next(i for i in instances(ws.pack, nid, tout=True) if i["id"] == eid)
cles = {s["cle"]: s for s in inst["styles"]}
assert "alignement" in cles and "alignement_v" in cles, list(cles)
assert [o["valeur"] for o in cles["alignement"]["options"]] == ["left", "center", "right"]
assert cles["alignement"]["section"] and cles["alignement_v"]["section"] and cles["alignement"]["section"] != cles["alignement_v"]["section"]
# un texte natif du pack n'affiche rien de plus
natif = [i for i in instances(ws.pack, "equipement", tout=True) if i["node"].nom == inst["node"].nom]
assert natif and all("alignement" not in {s["cle"] for s in i["styles"]} for i in natif)

w = ui.MainWindow(ws)
w.show()
from yacm_engine.styles import type_of_style
sid = next(i for i, st in ws.pack.styles.items() if type_of_style(ws.pack, st) == nid)
w.action_new(sid)
assert w.card["type"] == nid
fw = {f.ctx.spec["cle"]: f for f in w.panels.fws if getattr(f.ctx, "id", None) == eid and f.kind == "style"}
assert "alignement" in fw and "alignement_v" in fw, list(fw)
cb = fw["alignement"].combo
assert cb.currentData() == "center"                                  # valeur par défaut = rendu actuel
w.card["valeurs"][f"{eid}.texte"] = "Une légende"
cb.setCurrentIndex(cb.findData("right"))
assert w.card["valeurs"].get(f"{eid}.alignement") == "right", w.card["valeurs"]
fw["alignement_v"].combo.setCurrentIndex(fw["alignement_v"].combo.findData("bottom"))
assert w.card["valeurs"].get(f"{eid}.alignement_v") == "bottom"
# rechargement de la carte : les combos reprennent la valeur
w.panels.load(w.card)
assert fw["alignement"].combo.currentData() == "right" and fw["alignement_v"].combo.currentData() == "bottom"

# texte riche : un seul réglage (gauche par défaut), proposé par la recette
rid = ws.ajouter_element(nid, "texte_riche", {"nom": "Récit"})
ri = next(i for i in instances(ws.pack, nid, tout=True) if i["id"] == rid)
rs = {s["cle"]: s for s in ri["styles"]}
assert "alignement" in rs and "alignement_v" not in rs, list(rs)
w.dirty = False                                                  # sinon « Enregistrer ? » bloque le test
w.action_new(sid)
f2 = next(f for f in w.panels.fws if getattr(f.ctx, "id", None) == rid and f.kind == "style" and f.ctx.spec["cle"] == "alignement")
assert f2.combo.currentData() == "left"
f2.combo.setCurrentIndex(f2.combo.findData("center"))
assert w.card["valeurs"].get(f"{rid}.alignement") == "center"
print("OK ui_alignement_texte")
