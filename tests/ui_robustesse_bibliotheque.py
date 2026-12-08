"""Audit de clôture de la bibliothèque de dégradés : fichiers aux champs de n'importe quel type, noms hostiles, recherches étranges, configuration abîmée ;
la liste du sélecteur, la bibliothèque et l'éditeur ne plantent jamais et ne perdent aucun dégradé valide."""
import json, os, random, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import dialogs, ui
from yacm_app.liste_degrades import ListeDegrades
from yacm_app.workspace import Workspace
from yacm_engine import degrade_edition as ed

rnd = random.Random(20261208)
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
d = Path(ws.pack.user) / "degrades"
d.mkdir(parents=True, exist_ok=True)
STOPS = [{"pos": 0, "couleur": "#ff0000"}, {"pos": 1, "couleur": "#0000ff"}]
BIZARRE = [None, 5, -1.5, True, "", "  ", "x" * 5000, "é́​\x00", "{n} {k} {0}", "../../x", ["a", 1, None, ["b"]], {"a": {"b": [1]}}, 10 ** 30, float("1e308")]
valides = 0
for n in range(300):
    e = {"id": f"f{n}", "nom": rnd.choice(BIZARRE + [f"Nom {n}"]), "stops": rnd.choice([STOPS, STOPS, [], None, "x", [{"pos": "a", "couleur": 1}], STOPS * 3])}
    for cle in ("groupe", "tags", "ordre", "modifiable", "nuancier"):
        if rnd.random() < 0.6:
            e[cle] = rnd.choice(BIZARRE)
    (d / f"f{n}.json").write_text(json.dumps(e, ensure_ascii=False), encoding="utf-8")
(d / "casse.json").write_text("{pas du json", encoding="utf-8")
ws.pack.reload()
valides = [i for i in ws.degrades if i.startswith("f")]
assert valides, "au moins quelques dégradés lisibles"
for i in valides:
    assert isinstance(ws.degrades[i]["stops"], list) and len(ws.degrades[i]["stops"]) >= 2

# la liste du sélecteur, toutes les recherches
liste = ListeDegrades(ws)
for q in ["", " ", "x" * 300, "é", "\x00", "{n}", "../..", "nom 1", "*", "\\", "𝔘𝔫𝔦𝔠𝔬𝔡𝔢", "a b c d e f g h i j k l m n o p"]:
    liste.recherche.setText(q)
    assert isinstance(liste.lignes(q), list)
liste.recherche.setText("")
assert {i for g, i in liste.modele.lignes if g == "degrade"} == set(ws.degrades), "aucun dégradé valide perdu dans la liste"
for i in valides[:60]:
    liste.modele.data(liste.modele.index(0)); ws.etiquettes_degrade(i)

# la bibliothèque : tous les filtres, toutes les combinaisons
fenetre = dialogs.PalettesDialog(ws)
w = fenetre.degrades
for c in (w.c_origine, w.c_groupe, w.c_etiquette, w.c_teinte):
    for k in range(c.count()):
        c.setCurrentIndex(k)
        w.ids_filtres()
        w._etat()
    c.setCurrentIndex(0)
w.chk_favoris.setChecked(True); w.remplir(); w.chk_favoris.setChecked(False)
w.liste.selectAll(); w._etat(); w.liste.clearSelection()
assert set(w.ids_filtres()) == set(ws.degrades)

# l'éditeur sur chaque dégradé lisible ; fiche et enregistrement avec des textes hostiles
garde = []
for i in valides[:25]:
    dlg = dialogs.GradientDialog(ws, ws.peinture_degrade(i), mode="copie", cible_id=i)
    garde.append(dlg)
    dlg.ed_groupe.setText(rnd.choice([x for x in BIZARRE if isinstance(x, str)]))
    dlg.ed_tags.setText(",".join(str(rnd.choice(BIZARRE)) for _ in range(30)))
    dlg.annuler(); dlg.retablir(); dlg._outil(ed.miroir)
    dlg.result_value(); dlg.meta()
avant = len(ws.degrades)
for nom in ["", " ", "x" * 3000, "{n}", "{", "}", "a/b\\c", "\x00\x01", "Ωmega", "../../etc"]:
    try:
        ws.save_degrade({"stops": STOPS}, nom, meta={"groupe": nom, "tags": [nom] * 50})
    except ValueError:
        pass                                                                    # NomPrisError (un nom déjà pris) : attendu, jamais autre chose
for lus in ([], [{"nom": "", "stops": STOPS}], [{"nom": "x" * 9999, "stops": STOPS}] * 3, [{"nom": "{n} (importé)", "stops": STOPS}] * 5):
    for conflit in ("renommer", "remplacer", "ignorer"):
        try:
            ws.importer_degrades([dict(x) for x in lus], conflit)
        except (ValueError, KeyError):
            pass
assert len(ws.degrades) >= avant
# configuration abîmée
for brut in (None, "x", 5, [], {"favoris": "x", "recents": 5, "etiquettes": [1]}, {"etiquettes": {f"i{n}": ["t"] * 99 for n in range(300)}}):
    ws.set_config("palette_degrades", brut)
    ListeDegrades(ws).deleteLater(); w.remplir(); ws.chercher_degrades("a"); ws.etiquettes_connues_degrades()
print("OK ui_robustesse_bibliotheque")
