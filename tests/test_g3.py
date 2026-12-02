"""Lot G3 (généricité) : profils d'export de planche (libre, Tabletop Simulator, profils du pack), compatibilité avec l'ancien réglage « limite TTS »."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_engine import Pack
from yacm_app.deck import PROFIL_LIBRE, PROFIL_TTS, profil_defaut, profils_export, sheet_plan
from yacm_app.dialogs import ExportDialog
from yacm_app.workspace import Workspace

# 1. calcul : ancien booléen = profils intégrés ; limites lues dans le profil
a, b = sheet_plan(52, 4, 13, True, (750, 1050)), sheet_plan(52, 4, 13, PROFIL_TTS, (750, 1050))
assert a == b and a["reduit"] and a["hors_limites"] and a["size"][0] <= 8064
l = sheet_plan(52, 4, 13, False, (750, 1050)); assert l == sheet_plan(52, 4, 13, PROFIL_LIBRE, (750, 1050)) and not l["reduit"] and not l["hors_limites"] and l["size"] == (9750, 4200)
pf = {"id": "x", "nom": "X", "max_px": 1500, "max_lignes": 2}
p = sheet_plan(6, 3, 2, pf, (1000, 1000)); assert p["hors_limites"] and p["scale"] == 0.5 and p["size"] == (1000, 1500), p
assert not sheet_plan(6, 2, 3, pf, (500, 500))["hors_limites"]

# 2. profils du pack : ajout, remplacement d'un profil intégré, entrées invalides ignorées
pk = Pack(ROOT / "exemples" / "cartes_classiques")
ids = [x["id"] for x in profils_export(pk)]; assert ids == ["libre", "tts", "impression"], ids
class Faux:
    manifest = {"export": {"profils": [{"id": "tts", "nom": "TTS maison", "max_px": 4096}, {"id": 5}, "x", {"id": "bad", "max_px": -3, "grille": [1], "fond": 7},
                                       {"nom": "sans id"}]}}
pf = {x["id"]: x for x in profils_export(Faux)}
assert pf["tts"]["nom"] == "TTS maison" and pf["tts"]["max_px"] == 4096 and "max_lignes" not in pf["tts"]
assert pf["bad"] == {"id": "bad", "nom": "bad"} and set(pf) == {"libre", "tts", "bad"}, pf
assert [x["id"] for x in profils_export(None)] == ["libre", "tts"]

# 3. profil d'un deck : enregistré > défaut du pack > ancien réglage
assert profil_defaut(pk, {"profil": "tts"}) == "tts" and profil_defaut(pk, {}) == "impression" and profil_defaut(pk, {"profil": "inconnu"}) == "impression"
assert profil_defaut(None, {"limite_tts": False}) == "libre" and profil_defaut(None, {"limite_tts": True}) == "tts" and profil_defaut(None, {}) == "tts"

# 4. dialogue : pack WHQ inchangé (TTS par défaut, réglages conservés), pack de preuve (profil du pack)
QMessageBox.exec = lambda self: 0
ws = Workspace(user=Path(tempfile.mkdtemp())); ws.create_project("T"); ws.open_project("t")
c = ws.new_card("tresor_classique")
for k in range(3): ws.save_card(c, ws.project / f"c{k}.yacmcard")
files = ws.card_files()
d = ExportDialog(ws, files, c, "c0")
assert d.profil()["id"] == "tts" and (d.sp_rows.value(), d.sp_cols.value()) == (7, 10), (d.profil(), d.sp_rows.value())
d.set_profil("libre"); assert "Hors limites" not in d.lbl_warn.text()
d.sp_rows.setValue(8); d.set_profil("tts"); assert (d.sp_rows.value(), d.sp_cols.value()) == (7, 10)         # le profil impose sa grille quand on le choisit
d.sp_rows.setValue(9); assert "Hors limites du profil « Tabletop Simulator »" in d.lbl_warn.text() and "7 lignes × 10 colonnes" in d.lbl_warn.text(), d.lbl_warn.text()
d.set_profil("libre"); d._save_choices()
g = ws.deck()["grille"]; assert g["profil"] == "libre" and g["limite_tts"] is False
d2 = ExportDialog(ws, files, c, "c0"); assert d2.profil()["id"] == "libre"                      # réglage retrouvé à la réouverture
# ancien deck (sans « profil ») avec limite_tts : l'ancien réglage est respecté
dk = ws.deck(); dk["grille"].pop("profil"); dk["grille"]["limite_tts"] = False; ws.save_deck(dk)
assert ExportDialog(ws, files, c, "c0").profil()["id"] == "libre"

tmp = Path(tempfile.mkdtemp()); root = tmp / "app"
shutil.copytree(ROOT / "DATA", root / "DATA"); shutil.copytree(ROOT / "exemples" / "cartes_classiques", root / "PACKS" / "cartes_classiques")
w2 = Workspace(root=root, user=tmp / "u"); w2.create_project("J"); w2.open_project("j")
m = w2.new_card("classique")
for k in range(5): w2.save_card(m, w2.project / f"c{k}.yacmcard")
f2 = w2.card_files(); d3 = ExportDialog(w2, f2, m, "c0")
assert d3.profil()["id"] == "impression" and "Planche à imprimer : 7 colonnes" not in d3.lbl_info.text()       # défaut du pack ; grille du deck conservée à l'ouverture
d3.set_profil("impression"); assert (d3.sp_rows.value(), d3.sp_cols.value()) == (3, 3) and d3.bg == "#ffffff"
assert "Planche à imprimer : 3 colonnes × 3 lignes, 5 cartes." in d3.lbl_info.text(), d3.lbl_info.text()
d3.chk_card.setChecked(False); d3.chk_all.setChecked(False); d3.chk_sheet.setChecked(True)
out = tmp / "out"; d3.ed_dir.setText(str(out)); d3.custom = True; d3._export()
im = QImage(str(next(out.glob("*.png")))); assert (im.width(), im.height()) == (2250, 3150), (im.width(), im.height())   # 3×3 cartes de 750×1050, aucune réduction
print("G3 OK")
