"""Fichier fait avec un type personnel d'un autre ordinateur : le pack est installé (même version) mais pas le type ; le fichier l'embarque.
`check_file` le signale (`types_absents`) et le pack du fichier le rend utilisable ; si l'utilisateur a déjà le type, rien n'est signalé."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import fichiers, render_card
from yacm_engine import types_perso as tp
from yacm_engine.fichiers_types import types_embarques

tmp = Path(tempfile.mkdtemp())
for nom in ("a", "b"):
    shutil.copytree(ROOT / "exemples" / "cartes_classiques", tmp / nom / "PACKS" / "cartes_classiques")
import json
(tmp / "a" / "PACKS" / "cartes_classiques" / "collections").mkdir()                        # une collection que seul l'ordinateur de l'auteur possède
(tmp / "a" / "PACKS" / "cartes_classiques" / "collections" / "couleurs.json").write_text(json.dumps({"nom": "Couleurs", "autre": "Autre…", "entrees": [
    {"valeur": "c", "libelle": "Coeur", "image": "coeur_grand.png"}]}), encoding="utf-8")
from yacm_engine import collections_edition as ce
ws = Workspace(user=tmp / "a")                                # l'ordinateur où le type personnel existe
ws.open_pack("cartes_classiques")
nid = tp.dupliquer(ws.pack, "carte_jeu", "Mon type", "mon_type")
iid = tp.ajouter_element(ws.pack, nid, "collection_images", {"nom": "Symbole", "collection": "couleurs"})
ws.pack.reload()
perso = ce.ajouter(ws.pack, "couleurs", "Mon pique", image=ROOT / "exemples" / "cartes_classiques" / "images" / "pique_grand.png")      # une entrée de l'utilisateur, que le fichier emporte
ws.open_project(ws.create_project("D").name)
carte = ws.new_card("carte_jeu")
carte["valeurs"][f"{iid}.choix"] = perso
carte["type"] = nid                                         # une carte de ce type personnel
ws.write_copy(carte, tmp / "copie.yacmcard", "minimal")
assert nid in types_embarques(tmp / "copie.yacmcard")

ws_b = Workspace(user=tmp / "b")                              # une installation neuve : le pack, pas le type
chk = ws_b.check_file(tmp / "copie.yacmcard")
assert chk["statut"] == "installe" and chk["types_absents"] == [nid], chk
ws_b.use_file_pack(tmp / "copie.yacmcard", "embarque")
assert nid in ws_b.pack.types
img = render_card(fichiers.read(tmp / "copie.yacmcard")["carte"], ws_b.pack)
assert img.width() > 0

# --- importer le type dans les types de l'utilisateur : il garde son identifiant, la collection absente est recréée, le fichier n'a plus rien à signaler
ws_b.use_file_pack(tmp / "copie.yacmcard", "types")
assert nid in ws_b.pack.types_perso and ws_b.pack.types_perso[nid]["etat"] == "ok" and "couleurs" in ws_b.pack.collections_def, list(ws_b.pack.types_perso)
col = ws_b.pack.collection("couleurs")                                                      # recréée avec l'entrée et l'image que le fichier emporte
mienne = next(o for o in col["entrees"] if o["valeur"] == perso)
assert mienne["libelle"] == "Mon pique" and ws_b.pack.abspath(mienne["image"]).is_file(), col["entrees"]
assert ws_b.check_file(tmp / "copie.yacmcard")["types_absents"] == []
assert not ws_b.errors, ws_b.errors
assert render_card(fichiers.read(tmp / "copie.yacmcard")["carte"], ws_b.pack).width() > 0

assert ws.check_file(tmp / "copie.yacmcard")["types_absents"] == []        # chez l'auteur, le type est là
carte2 = ws.new_card("carte_jeu")                                           # type du pack : rien à signaler
ws.write_copy(carte2, tmp / "pack.yacmcard", "minimal")
assert ws_b.check_file(tmp / "pack.yacmcard")["types_absents"] == []

# --- un fichier piégé n'écrit jamais hors du pack : image hors du dossier de la collection, identifiant de collection en chemin
import zipfile
def piege(dest, modif):
    with zipfile.ZipFile(tmp / "copie.yacmcard") as src, zipfile.ZipFile(dest, "w") as out:
        for n in src.namelist():
            out.writestr(n, modif(n, src.read(n)))
        out.writestr("pack/images/../../../evil.png", b"x")
def image_hors(n, data):
    if n == "pack/collections_fichier/couleurs.json":
        o = json.loads(data); o["entrees"][0]["image"] = "../../../evil.png"; return json.dumps(o)
    return data
def cid_chemin(n, data):
    if n.startswith("pack/types/"):
        return data.replace(b"$collections.couleurs", b"$collections.../../../evil")
    return data
for nom, modif in (("image_hors", image_hors), ("cid_chemin", cid_chemin)):
    shutil.copytree(ROOT / "exemples" / "cartes_classiques", tmp / nom / "PACKS" / "cartes_classiques")
    ws_c = Workspace(user=tmp / nom); ws_c.open_pack("cartes_classiques")
    piege(tmp / f"{nom}.yacmcard", modif)
    try:
        importer = __import__("yacm_engine.types_du_fichier", fromlist=["importer_types"]).importer_types
        importer(tmp / f"{nom}.yacmcard", ws_c.pack, [nid])
    except ValueError:
        pass
    sorties = [p for p in tmp.rglob("evil*")]
    assert not sorties, (nom, sorties)
print("OK")
