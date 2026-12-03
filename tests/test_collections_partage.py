"""Partage d'une collection : export / import `.yacmlib` entre deux installations du même pack ; refus des archives invalides."""
import json, os, shutil, sys, tempfile, zipfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QColor
from yacm_engine import Pack
from yacm_engine import collections_edition as ce, collections_partage as cs

tmp = Path(tempfile.mkdtemp())
def png(nom, couleur):
    im = QImage(40, 40, QImage.Format_ARGB32); im.fill(QColor(couleur)); f = tmp / nom; im.save(str(f)); return str(f)

def fabrique(droits=None):
    d = Path(tempfile.mkdtemp()) / "cartes_classiques"
    shutil.copytree(ROOT / "exemples" / "cartes_classiques", d)
    (d / "collections").mkdir()
    col = {"nom": "Symboles", "entrees": [{"valeur": "r", "libelle": "Rouge", "image": "coeur_grand.png"}, {"valeur": "v", "libelle": "Vert", "image": "pique_grand.png"}]}
    if droits: col["droits"] = droits
    (d / "collections" / "symboles.json").write_text(json.dumps(col), encoding="utf-8")
    return d

source = fabrique()
a = Pack(source, user=Path(tempfile.mkdtemp()))
try: cs.exporter(a, "symboles", tmp / "vide.yacmlib"); raise SystemExit("rien à exporter : refus attendu")
except ValueError: pass
v1 = ce.ajouter(a, "symboles", "Étoile", texte="ETOILE", image=png("e.png", "#0000ff"))
v2 = ce.ajouter(a, "symboles", "Lune")
ce.modifier(a, "symboles", "r", libelle="Rubis")
ce.masquer(a, "symboles", "v")
f = cs.exporter(a, "symboles", tmp / "mes_symboles" / f"x{cs.EXT}")
with zipfile.ZipFile(f) as zf:
    noms = zf.namelist()
assert cs.CONTENU in noms and sum(n.startswith("images/COLLECTIONS/symboles/") for n in noms) == 1, noms

# --- import sur une autre installation
b = Pack(source, user=Path(tempfile.mkdtemp()))
r = cs.importer(b, f)
assert r == {"collection": "symboles", "ajoutees": 2, "ignorees": 0, "modifiees": 1}, r
liste = {o["valeur"]: o for o in b.token("$collections.symboles")}
assert liste[v1]["libelle"] == "Étoile" and liste[v1]["texte"] == "ETOILE" and liste[v2]["libelle"] == "Lune", liste
assert liste["r"]["libelle"] == "Rubis" and liste["v"]["masque"], liste
img = b.abspath(liste[v1]["image"]); assert img is not None and img.is_file() and str(b.user) in str(img)
assert not any(p.name.startswith(".import") for p in (Path(b.user) / "images" / "COLLECTIONS" / "symboles").glob("*")), "fichier temporaire laissé"
# réimporter ne remplace rien
r = cs.importer(b, f)
assert r["ajoutees"] == 0 and r["ignorees"] == 2 and r["modifiees"] == 0, r
assert [o["valeur"] for o in b.token("$collections.symboles")].count(v1) == 1

# --- refus (rien n'est écrit)
avant = json.dumps(cp_delta := None)
autre_pack = Path(tempfile.mkdtemp()) / "autre"; shutil.copytree(source, autre_pack)
m = json.loads((autre_pack / "pack.json").read_text()); m["id"] = "autre"; (autre_pack / "pack.json").write_text(json.dumps(m))
c = Pack(autre_pack, user=Path(tempfile.mkdtemp()))
sans_col = Pack(ROOT / "exemples" / "cartes_classiques", user=Path(tempfile.mkdtemp()))
faux = tmp / "faux.yacmlib"; faux.write_bytes(b"pas un zip")
mauvais = tmp / "mauvais.yacmlib"
with zipfile.ZipFile(mauvais, "w") as zf: zf.writestr("bibliotheque.json", json.dumps({"format": 99}))
traversal = tmp / "chemin.yacmlib"
with zipfile.ZipFile(traversal, "w") as zf:
    zf.writestr("bibliotheque.json", json.dumps({"format": 1, "collection": "symboles", "pack": {"id": "cartes_classiques"}, "ajouts": [
        {"valeur": "x1", "libelle": "X", "image": "COLLECTIONS/symboles/../../../evil.png"}, {"valeur": "x2", "libelle": "Y", "image": "COLLECTIONS/symboles/a.exe"}]}))
    zf.writestr("images/COLLECTIONS/symboles/../../../evil.png", b"x"); zf.writestr("images/COLLECTIONS/symboles/a.exe", b"x")
for pk, fichier in ((c, f), (sans_col, f)):
    try: cs.importer(pk, fichier); raise SystemExit("refus attendu")
    except ValueError: pass
for fichier in (mauvais,):
    try: cs.importer(b, fichier); raise SystemExit("refus attendu")
    except ValueError: pass
try: cs.importer(b, faux); raise SystemExit("refus attendu")
except (ValueError, zipfile.BadZipFile): pass
d = Pack(source, user=Path(tempfile.mkdtemp()))
r = cs.importer(d, traversal)                                                        # les entrées sont reprises, jamais ces images
assert r["ajoutees"] == 2 and not any("image" in o and o["valeur"] in ("x1", "x2") for o in d.token("$collections.symboles")), d.token("$collections.symboles")
assert not (Path(d.user).parent / "evil.png").exists()

# --- droits : un pack qui interdit l'ajout n'accepte pas d'entrées importées
e = Pack(fabrique({"ajouter": False}), user=Path(tempfile.mkdtemp()))
r = cs.importer(e, f)
assert r["ajoutees"] == 0 and r["ignorees"] == 2, r
print("OK")
