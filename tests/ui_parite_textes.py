"""Les textes créés par recette ont les mêmes réglages que les textes natifs : sans accents, interligne auto, tailles, coupure sur deux lignes ;
plus de titre de section brut « Interligne – {nom} » dans l'onglet Style."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication, QLabel
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
from yacm_engine import uimodel
from yacm_engine.styles import type_of_style

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
nid = ws.dupliquer_type("equipement", "Essai parité")
ids = {r: ws.ajouter_element(nid, r, {"nom": f"T {r}"}) for r in ("texte_libre", "texte_fixe")}
ws.ajouter_element(nid, "rectangle", {"nom": "Bande"})                 # ses titres de section ne doivent pas montrer « {nom} »
ins = {i["id"]: i for i in uimodel.instances(ws.pack, nid, tout=True)}
for r, iid in ids.items():
    st = {s["cle"] for s in ins[iid]["styles"]}
    assert {"alignement", "interligne_auto", "taille_max", "taille_min", "deux_lignes_auto", "gain_deux_lignes"} <= st, (r, st)
    assert "sans_accents" in {c["cle"] for c in ins[iid]["champs"]}, r
sid = next(i for i, s in ws.pack.styles.items() if type_of_style(ws.pack, s) == nid)
w = ui.MainWindow(ws)
w.show()
w.dirty = False
w.action_new(sid)
titres = [t.text() for t in w.findChildren(QLabel) if t.objectName() == "sectionTitle"]
assert not any("{" in t for t in titres), titres
assert "INTERLIGNE" in titres and "TAILLES DU TEXTE" in titres, titres
# les valeurs du pack s'affichent (60 / 20), pas la borne basse du champ
iid = ids["texte_libre"]
fw = next(f for f in w.panels.fws if f.ctx.id == iid and f.ctx.spec.get("cle") == "taille_max")
assert fw.spin.value() == 60.0, fw.spin.value()
fw.spin.setValue(72.0)
assert w.card["valeurs"][f"{iid}.taille_max"] == 72.0
fw.spin.setValue(60.0)
assert f"{iid}.taille_max" not in w.card["valeurs"]                           # valeur du type : la clé est retirée
print("OK ui_parite_textes")
