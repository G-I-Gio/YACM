"""Import de cartes dans le deck ouvert : .yacmcard multiples, cartes d'un .yacmdeck, à la suite, noms libres, annulation, refus d'un autre pack."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import fichiers

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
pk = ws.pack
tid = "tresor_classique"

# deck source avec 3 cartes (ordre explicite), fichiers cartes seules
ws.open_project(ws.create_project("Source").name)
noms = []
for i, t in enumerate(("Alpha", "Beta", "Gamma")):
    c = ws.new_card(tid)
    ws.set_card_title(c, t)
    p = ws.project / f"{t.lower()}.yacmcard"
    ws.save_card(c, p)
    noms.append(p)
src = tmp / "src.yacmdeck"
assert ws.export_deck_file(src, "aucun") == 3
une = tmp / "une.yacmcard"
fichiers.write_card(une, fichiers.read(noms[1], pk)["carte"], pk, "aucun")

# deck cible : une carte existante
ws.open_project(ws.create_project("Cible").name)
c0 = ws.new_card(tid)
ws.set_card_title(c0, "Beta")
ws.save_card(c0, ws.project / "beta.yacmcard")
ids_avant = {fichiers.read(f, pk)["carte"].get("id") for f in ws.card_files()}

# 1. une carte seule + un deck : tout est ajouté à la suite, rien n'est remplacé
b = ws.importer_cartes([une, src])
assert b["cartes"] == 4 and b["fichiers"] == 2 and not b["erreurs"], b
files = ws.card_files()
assert len(files) == 5 and files[0].name == "beta.yacmcard", [f.name for f in files]
assert [ws.card_title(ws.load_card(f)) for f in files][1:] == ["Beta", "Alpha", "Beta", "Gamma"]
assert len({f.name for f in files}) == 5                                     # noms de fichiers tous distincts
ids = [ws.load_card(f).get("id") for f in files]
assert len(set(ids)) == 5 and ids[0] in ids_avant, ids                       # nouveaux identifiants

# 2. un fichier illisible n'empêche pas les autres
bad = tmp / "casse.yacmcard"
bad.write_bytes(b"pas un zip")
b = ws.importer_cartes([bad, une])
assert b["cartes"] == 1 and len(b["erreurs"]) == 1 and "casse" in b["erreurs"][0], b

# 3. annulation en une opération
n = len(ws.card_files())
b = ws.importer_cartes([src])
assert len(ws.card_files()) == n + 3
op = ws.journal.history_ops()[0]
assert op is not None and op["label"] == "Import de cartes", op
ws.undo_op(op["id"])
assert len(ws.card_files()) == n, len(ws.card_files())

# 4. un autre pack est refusé, le deck reste intact
avant = len(ws.card_files())
data = fichiers.read(une, pk)
data["pack"] = {"id": "autre_pack", "version": "1"}
import zipfile, json
autre = tmp / "autre.yacmcard"
with zipfile.ZipFile(une) as zi, zipfile.ZipFile(autre, "w") as zo:
    for it in zi.infolist():
        raw = zi.read(it)
        if it.filename == fichiers.CONTENU:
            d = json.loads(raw.decode("utf-8"))
            d["pack"] = {"id": "autre_pack", "version": "1"}
            raw = json.dumps(d).encode("utf-8")
        zo.writestr(it, raw)
b = ws.importer_cartes([autre])
assert b["cartes"] == 0 and len(b["erreurs"]) == 1 and "autre_pack" in b["erreurs"][0], b
assert len(ws.card_files()) == avant

# 4 bis. fichiers abîmés ou faits à la main : refusés proprement, jamais d'exception
def contenu_de(chemin, modif):
    nouveau = tmp / chemin
    with zipfile.ZipFile(src) as zi, zipfile.ZipFile(nouveau, "w") as zo:
        for it in zi.infolist():
            raw = zi.read(it)
            if it.filename == fichiers.CONTENU:
                raw = json.dumps(modif(json.loads(raw.decode("utf-8")))).encode("utf-8")
            zo.writestr(it, raw)
    return nouveau


def carte_a(d):
    return next(iter(d["cartes"].values()))


cas = {
    "cartes_liste.yacmdeck": lambda d: {**d, "cartes": [1, 2]},
    "cartes_nombre.yacmdeck": lambda d: {**d, "cartes": 3.5},
    "carte_liste.yacmdeck": lambda d: {**d, "cartes": {"x.yacmcard": []}},
    "carte_texte.yacmdeck": lambda d: {**d, "cartes": {"x.yacmcard": "du texte", "y.yacmcard": carte_a(d)}},
    "type_dict.yacmdeck": lambda d: {**d, "cartes": {"x.yacmcard": {**carte_a(d), "type": {"a": 1}}}},
    "style_dict.yacmdeck": lambda d: {**d, "cartes": {"x.yacmcard": {**carte_a(d), "style_origine": {"id": {"z": 1}}}}},
    "valeurs_entier.yacmdeck": lambda d: {**d, "cartes": {"x.yacmcard": {**carte_a(d), "valeurs": 5}}},
    "pack_texte.yacmdeck": lambda d: {**d, "pack": "x"},
    "ordre_mixte.yacmdeck": lambda d: {**d, "deck": {**d["deck"], "ordre": [1, ["a"], {"b": 1}, None]}},
}
for nom, modif in cas.items():
    f = contenu_de(nom, modif)
    b = ws.importer_cartes([f])                                           # ne lève rien
    for c in b["chemins"]:
        ws.load_card(c)                                                   # ce qui est entré se relit
for nom in ("pack_texte.yacmdeck", "pack_liste.yacmdeck", "pack_vide.yacmdeck"):          # l'ouverture normale refuse aussi proprement
    f = contenu_de(nom, lambda d, nom=nom: {**d, "pack": {"pack_texte.yacmdeck": "x", "pack_liste.yacmdeck": [1], "pack_vide.yacmdeck": {}}[nom]})
    try:
        ws.check_file(f)
        raise AssertionError("aurait dû refuser " + nom)
    except ValueError:
        pass
n_ok = len(ws.card_files())
# octets abîmés dans les données compressées
raw = bytearray(src.read_bytes())
for i in range(60, len(raw) - 200, 37):
    raw[i] ^= 0xFF
abime = tmp / "abime.yacmdeck"
abime.write_bytes(bytes(raw))
b = ws.importer_cartes([abime, src])
assert b["erreurs"] and b["cartes"] >= 3, b                              # l'archive abîmée est refusée, le bon fichier passe

# 5. sans deck ouvert : refus net
ws.close_project()
try:
    ws.importer_cartes([une])
    raise AssertionError("aurait dû refuser")
except ValueError:
    pass

# 6. interface : l'action ajoute à la suite du deck ouvert (sélecteur simulé), crée un deck si besoin, signale les refus
from PySide6.QtWidgets import QFileDialog, QMessageBox
from yacm_app import ui

tmp2 = Path(tempfile.mkdtemp())
ws2 = Workspace(user=tmp2)
ui.apply_theme(app, tmp2 / "c")
w = ui.MainWindow(ws2)
w.show()
w.dirty = False
ws2.open_project(ws2.create_project("Cible UI").name)
w.refresh_gallery()
choix = {"f": [str(une), str(src)]}
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: (choix["f"], ""))
msgs = []
QMessageBox.warning = staticmethod(lambda *a, **k: msgs.append(a[2]))
w.action_importer_cartes()
assert len(ws2.card_files()) == 4 and w.gallery.count() == 4, (len(ws2.card_files()), w.gallery.count())
assert not msgs
choix["f"] = [str(bad), str(une)]
w.action_importer_cartes()
assert len(ws2.card_files()) == 5 and len(msgs) == 1 and "casse" in msgs[0], msgs
choix["f"] = []
w.action_importer_cartes()                                                   # annulation du choix : rien ne bouge
assert len(ws2.card_files()) == 5
print("OK test_import_cartes")
