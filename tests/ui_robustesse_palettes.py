"""Robustesse des palettes (audit du 06/12) : manifeste mal formé, fichiers de dégradés invalides ou aux identifiants dangereux, CSV hostile,
rappels de la fenêtre qui échouent, pack sans dossier `degrades/` ni `couleurs/`."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMenu
app = QApplication([])
from yacm_app import dialogs, ui, widgets_peinture as wp
from yacm_app.workspace import Workspace
from yacm_engine import degrades_csv, droits_palettes, entrees_palette

# 1. manifeste mal formé : jamais d'exception, les droits restent ouverts, le contrôleur signale
for v in (3, "x", [1], {"degrades": 3}, {"degrades": [1]}, {"degrades": {"ajouter": "non"}}, None):
    assert droits_palettes.peut_ajouter({"palettes": v}, "degrades"), v
assert not droits_palettes.peut_ajouter({"palettes": {"degrades": {"ajouter": False}}}, "degrades")

# 2. module : identifiant sûr, tri tolérant, dégradés valides
assert entrees_palette.id_sur("ok-1~x", "stem") == "ok-1~x"
for mauvais in ("../../x", "a/b", "a\\b", "..", ".", "", "  ", None, 3, ["a"], "a\0b"):
    assert entrees_palette.id_sur(mauvais, "stem") == "stem", mauvais
assert sorted([{"nom": ["l"], "ordre": "x"}, {"nom": "a", "ordre": 2}, {"nom": 3}], key=entrees_palette.cle_tri)
S2 = [{"pos": 0, "couleur": "#ffffff"}, {"pos": 1, "couleur": "#000000"}]
err = []
ok = entrees_palette.degrades_valides({"bon": {"stops": S2, "nom": "Bon"}, "nom_liste": {"stops": S2, "nom": ["x"]}, "vide": {"stops": []}, "un": {"stops": S2[:1]},
                                      "sans": {}, "chaine": {"stops": "abc"}, "hors": {"stops": [{"pos": 2, "couleur": "#fff"}, S2[1]]},
                                      "couleur": {"stops": [{"pos": 0, "couleur": None}, S2[1]]}, "bool": {"stops": [{"pos": True, "couleur": "#fff"}, S2[1]]},
                                      "court": {"stops": [{"pos": 0, "couleur": "#fff"}, {"pos": 1, "couleur": "#000"}]}}, err)
assert sorted(ok) == ["bon", "court", "nom_liste"] and ok["nom_liste"]["nom"] == "nom_liste" and len(err) == 7, (sorted(ok), err)

# 3. un pack dont des fichiers de dégradés sont invalides se charge quand même, signale, et n'écrit jamais hors de ses dossiers
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
d = ws.pack.user / "degrades"
d.mkdir(parents=True, exist_ok=True)
for k, v in {"b1": {"nom": "Sans stops"}, "b2": {"nom": ["liste"], "stops": S2, "ordre": "x"}, "b3": ["pas", "un", "dict"], "b4": {"nom": "Pos texte", "stops": [{"pos": "a", "couleur": "#fff"}, S2[1]]}}.items():
    (d / f"{k}.json").write_text(json.dumps(v), encoding="utf-8")
(d / "b5.json").write_text("{pas du json", encoding="utf-8")
ws.pack.reload()
assert "b2" in ws.degrades and ws.degrades["b2"]["nom"] == "b2" and not any(k in ws.degrades for k in ("b1", "b3", "b4", "b5"))
assert len([e for e in ws.pack.errors if "b1.json" in e or "b3.json" in e or "b4.json" in e or "b5.json" in e]) == 4, ws.pack.errors
dialogs.PalettesDialog(ws).deleteLater()
from yacm_app.liste_degrades import ListeDegrades
ListeDegrades(ws).deleteLater()                        # la liste affiche aussi les dégradés aux données bizarres
proj = ws.create_project("P"); ws.open_project(proj.name)
rd = proj / "ressources" / "degrades"
rd.mkdir(parents=True, exist_ok=True)
(rd / "evil.json").write_text(json.dumps({"id": "../../../../tmp/EVIL", "nom": "Evil", "stops": S2}), encoding="utf-8")
ws.apply_layers()
fichier = [i for i, e in ws.degrades.items() if e["_origine"] == "FICHIER"]
assert fichier == ["evil"], fichier
copie = ws.dupliquer_entree("degrades", "evil")
assert (ws.pack.user / "degrades" / f"{copie}.json").exists() and not list(Path("/tmp").glob("EVIL*"))

# 4. CSV hostile : refus clair ou lignes signalées, jamais d'exception brute
def csv(octets):
    f = tmp / "x.csv"; f.write_bytes(octets); return ws.importer_degrades_csv(f)
assert csv(b"")["ajoutes"] == 0
assert "invalide" in csv(b"A;#ffffff;0;#000000;1\x00\n")["erreurs"][0]
assert "hors de 0 à 1" in csv(b"A;#ffffff;nan;#000000;inf\n")["erreurs"][0]
assert csv("A‮\x07;#ffffff;0;#000000;1\n".encode())["ajoutes"] == 1 and "A‮\x07" not in [e["nom"] for e in ws.degrades.values()], "caractères de contrôle retirés"
for octets, mot in ((b"A" * 200000 + b";#ffffff;0;#000000;1\n", "illisible"), ("".join(f"G{i};#ffffff;0;#000000;1\n" for i in range(5100)).encode(), "refusé"),
                    (os.urandom(4000) + b"\x90\x81", "texte"), (b"x" * 2_100_000, "trop gros")):
    try:
        csv(octets)
    except ValueError as exc:
        assert mot in str(exc), (mot, exc)
    else:
        raise AssertionError(mot)
assert degrades_csv.lire("N;" + "x" * 500 + ";0;#000;1\n")[1], "ligne invalide signalée, pas d'exception"
long = degrades_csv.lire("N" * 500 + ";#ffffff;0;#000000;1\n")[0][0]["nom"]
assert len(long) == 120

# 5. les rappels de la fenêtre qui échouent n'empêchent ni l'ouverture ni la propagation
ws.apres_ouverture_projet = lambda: 1 / 0
ws.open_project(proj.name)
ws.sur_propagation = lambda d: 1 / 0
did = ws.save_degrade({"stops": S2}, "Z")
assert ws.propager_degrade(did) == 0

# 6. pack sans dossiers degrades/ ni couleurs/ : menu, fenêtre, import et export fonctionnent
src = Path(tempfile.mkdtemp()) / "cartes_classiques"
shutil.copytree(ROOT / "exemples" / "cartes_classiques", src)
assert not (src / "degrades").exists() and not (src / "couleurs").exists()
from yacm_engine import Pack
ws2 = Workspace(user=tempfile.mkdtemp())
ws2.pack = Pack(src, user=Path(tempfile.mkdtemp()))
assert ws2.degrades == {} and ws2.couleurs_nommees == {}
dlg = dialogs.PalettesDialog(ws2)
assert dlg.degrades.modele.rowCount() == 0 and dlg.degrades.boutons["nouveau"].isEnabled() and not dlg.degrades.boutons["supprimer"].isEnabled()
m = QMenu(); b = wp.PeintureButton(ws2); b._liste_degrades(wp._MenuPeinture()); ListeDegrades(ws2).deleteLater(); b._sections_couleurs(m)
f = tmp / "d.csv"; f.write_text("A;#ffffff;0;#000000;1\n", encoding="utf-8")
assert ws2.importer_degrades_csv(f)["ajoutes"] == 1 and ws2.exporter_degrades_csv(tmp / "o.csv", ("DATA", "USERDATA")) == 1
dlg.deleteLater(); del dlg
app.processEvents()
print("OK robustesse palettes")
