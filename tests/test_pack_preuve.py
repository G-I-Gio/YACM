"""G6 — pack de preuve de généricité : un jeu de 52 cartes à jouer (750×1050, aucun nœud propre, autre police, autre vocabulaire).
Il suit le parcours complet d'un créateur de pack : chargement, contrôle, rendu, séries (4 couleurs × 13 rangs), fenêtre, export carte et planche."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine.check import check_pack
from yacm_engine.graph import render_card
from yacm_app.workspace import Workspace
from yacm_app.deck import sheet_plan

tmp = Path(tempfile.mkdtemp()); root = tmp / "app"
shutil.copytree(ROOT / "DATA", root / "DATA")
shutil.copytree(ROOT / "exemples" / "cartes_classiques", root / "PACKS" / "cartes_classiques")
ws = Workspace(root=root, user=tmp / "u")
assert ws.pack.id == "cartes_classiques" and not ws.errors and not check_pack(ws.pack), (ws.errors, check_pack(ws.pack))
assert ws.pack.format == (750, 1050) or tuple(ws.pack.format) == (750, 1050)

ws.create_project("Jeu"); ws.open_project("jeu")
m = ws.new_card("classique")
lg = ws.serie_lignes_defaut("carte_jeu")
assert lg and lg[0]["valeurs"] == {"rang": "A-K", "couleur": "coeur-trefle"}, lg
plan = ws.plan_series("carte_jeu", None, lg, m)
assert len(plan["cartes"]) == 52 and len({x["fichier"] for x in plan["cartes"]}) == 52, len(plan["cartes"])
assert plan["cartes"][0]["nom"] == "A coeur" and plan["cartes"][-1]["fichier"] == "K_trefle"
r = ws.generate_series(m, lg, "Le jeu")
# une seule série : 13 rangs × 4 couleurs, un fichier par carte, nommé d'après rang et couleur (aucun suffixe numérique)
assert r["creees"] == 52 and len(ws.card_files()) == 52, (r, len(ws.card_files()))
assert {f.stem for f in ws.card_files()} >= {"a_coeur", "10_pique", "k_trefle"}, sorted(f.stem for f in ws.card_files())[:8]
c = ws.load_card(next(f for f in ws.card_files() if f.stem == "q_carreau")); im = render_card(c, ws.pack)
assert (im.width(), im.height()) == (750, 1050) and c["valeurs"]["couleur.choix"] == "carreau" and c["valeurs"]["rang.texte"] == "Q"

# fenêtre
from yacm_app.ui import MainWindow, apply_theme
apply_theme(app, tmp / "cache")
w = MainWindow(ws); w.show(); app.processEvents()
w._do_render(); app.processEvents()
assert w.windowTitle().strip(), "la fenêtre a un titre après un rendu"

# planche : 750×1050, grille 4×13 → limite TTS en pixels
pl = sheet_plan(52, 4, 13, True, (750, 1050))
print("planche TTS", pl)
pl2 = sheet_plan(52, 4, 13, False, (750, 1050)); print("planche libre", pl2)

# autres formats (paysage, très petit, très grand) : rendu et fenêtre sans erreur
import json
for fmt in ([1050, 750], [400, 400], [2000, 3000], [63, 88]):
    t2 = Path(tempfile.mkdtemp()); r2 = t2 / "app"
    shutil.copytree(ROOT / "DATA", r2 / "DATA"); shutil.copytree(ROOT / "exemples" / "cartes_classiques", r2 / "PACKS" / "cartes_classiques")
    pj = r2 / "PACKS" / "cartes_classiques" / "pack.json"; d = json.load(open(pj)); d["format"] = fmt; json.dump(d, open(pj, "w"))
    w2 = Workspace(root=r2, user=t2 / "u"); w2.create_project("J"); w2.open_project("j")
    c2 = w2.new_card("classique"); i2 = render_card(c2, w2.pack)
    assert (i2.width(), i2.height()) == tuple(fmt), (fmt, i2.size())
    w2.make_image_object(c2, "pique_petit.png")
    mw = MainWindow(w2); mw.show(); app.processEvents(); mw._do_render(); app.processEvents(); mw.close()
print("pack de preuve OK")
