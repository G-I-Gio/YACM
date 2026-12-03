"""Collections dans un fichier : les entrées de l'utilisateur voyagent avec les cartes (carte et deck, pack embarqué minimal ou complet), s'ouvrent chez quelqu'un qui ne les a pas,
et le choix « pack du fichier » fige la carte telle que l'auteur l'a vue alors que « version installée » suit la collection locale."""
import json, os, shutil, sys, tempfile, zipfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QColor
from yacm_app.workspace import Workspace
from yacm_engine import Pack, render_card, fichiers
from yacm_engine import collections_edition as ce

tmp = Path(tempfile.mkdtemp())
def png(nom, couleur):
    im = QImage(40, 40, QImage.Format_ARGB32); im.fill(QColor(couleur)); f = tmp / nom; im.save(str(f)); return str(f)
def pixel(img, x=50, y=50): return QColor(img.pixel(x, y)).name()

def fabrique_pack():
    d = Path(tempfile.mkdtemp()) / "cartes_classiques"
    shutil.copytree(ROOT / "exemples" / "cartes_classiques", d)
    for n, c in (("rouge.png", "#ff0000"), ("vert.png", "#00ff00")):
        im = QImage(40, 40, QImage.Format_ARGB32); im.fill(QColor(c)); im.save(str(d / "images" / n))
    (d / "collections").mkdir()
    (d / "collections" / "symboles.json").write_text(json.dumps({"nom": "Symboles", "autre": "Autre…", "entrees": [
        {"valeur": "r", "libelle": "Rouge", "image": "rouge.png"}, {"valeur": "v", "libelle": "Vert", "image": "vert.png"}]}), encoding="utf-8")
    t = json.loads((d / "types" / "carte_jeu.json").read_text(encoding="utf-8"))
    t["graphe"]["sym"] = {"noeud": "image_choix", "nom": "Symbole", "entrees": {"options": "$collections.symboles", "zone": [0, 0, 100, 100]}, "ui": {"section": "Carte", "ordre": 9}}
    t["pile"] = list(t.get("pile") or t["graphe"].keys()) + ["sym"]
    (d / "types" / "carte_jeu.json").write_text(json.dumps(t), encoding="utf-8")
    return d

def poste(source_pack):
    """Une installation : un espace de travail dont le pack est une copie de `source_pack`."""
    u = Path(tempfile.mkdtemp()); shutil.copytree(source_pack, u / "PACKS" / "cartes_classiques")
    ws = Workspace(user=u); ws.open_pack("cartes_classiques"); return ws

def rendu(pk, valeur): return render_card({"id": "c", "type": "carte_jeu", "valeurs": {"sym.choix": valeur}}, pk, 1.0)

source = fabrique_pack()
auteur = poste(source)
v = ce.ajouter(auteur.pack, "symboles", "Étoile", image=png("etoile.png", "#0000ff"))
ce.modifier(auteur.pack, "symboles", "r", libelle="Rubis", image=png("rubis.png", "#aa0000"))
carte = auteur.new_card(next(iter(auteur.types)))
carte["valeurs"]["sym.choix"] = v
assert pixel(rendu(auteur.pack, v)) == "#0000ff"

# --- le contenu du fichier, selon le niveau d'embarquement
fichiers_ecrits = {}
for mode in ("minimal", "complet"):
    f = tmp / f"c_{mode}.yacmcard"
    fichiers.write_card(f, carte, auteur.pack, mode)
    fichiers_ecrits[mode] = f
    with zipfile.ZipFile(f) as zf:
        noms = set(zf.namelist())
    snap = json.loads(zipfile.ZipFile(f).read("pack/collections_fichier/symboles.json"))
    assert {e["valeur"] for e in snap["entrees"]} == {v, "r"}, snap                        # l'entrée ajoutée et l'entrée modifiée du pack
    assert not any(n.startswith("pack/collections_utilisateur/") for n in noms), noms       # les écarts bruts restent chez l'utilisateur
    assert "pack/collections/symboles.json" in noms and any(n.startswith("pack/images/COLLECTIONS/symboles/") for n in noms), (mode, noms)
    assert sum(n == "pack/collections_fichier/symboles.json" for n in noms) == 1, "un seul instantané"
assert "pack/images/vert.png" in zipfile.ZipFile(fichiers_ecrits["minimal"]).namelist()     # un fichier minimal emporte les images de toute la collection
sans = tmp / "c_aucun.yacmcard"; fichiers.write_card(sans, carte, auteur.pack, "aucun")
assert not any(n.startswith("pack/") for n in zipfile.ZipFile(sans).namelist())             # sans pack embarqué : rien ne voyage

# --- chez un autre, « version installée » : l'entrée inconnue s'ajoute (origine « fichier »), ce que le destinataire a déjà gagne
for mode in ("minimal", "complet"):
    dest = poste(source)
    assert v not in [o["valeur"] for o in dest.pack.token("$collections.symboles")]
    dest.use_file_pack(fichiers_ecrits[mode], "installe"); dest.start_card_session(fichiers_ecrits[mode])
    liste = {o["valeur"]: o for o in dest.pack.token("$collections.symboles")}
    assert liste[v]["origine"] == "fichier" and liste[v]["libelle"] == "Étoile", liste
    assert liste["r"]["libelle"] == "Rouge" and liste["r"]["origine"] == "pack", liste["r"]          # la modification de l'auteur ne remplace pas la collection locale
    assert pixel(rendu(dest.pack, v)) == "#0000ff", (mode, "l'image de l'entrée voyage")
    try: ce.modifier(dest.pack, "symboles", v, libelle="X"); raise SystemExit("une entrée de fichier ne se modifie pas")
    except ValueError: pass
    copie = ce.dupliquer(dest.pack, "symboles", v)                                              # on l'adopte : elle devient la vôtre
    assert next(o for o in dest.pack.token("$collections.symboles") if o["valeur"] == copie)["origine"] == "perso" and pixel(rendu(dest.pack, copie)) == "#0000ff"
    assert ce.adopter(dest.pack, "symboles", [v]) == 1                                          # « Importer dans ma collection » : même valeur, donc la carte du fichier ne change pas
    o = next(o for o in dest.pack.token("$collections.symboles") if o["valeur"] == v)
    assert o["origine"] == "perso" and o["libelle"] == "Étoile" and pixel(rendu(dest.pack, v)) == "#0000ff" and [x["valeur"] for x in dest.pack.token("$collections.symboles")].count(v) == 1
    assert ce.adopter(dest.pack, "symboles") == 0                                               # rien d'autre à reprendre
    ce.supprimer(dest.pack, "symboles", v)                                                      # reprise annulée : l'entrée du fichier réapparaît
    assert next(o for o in dest.pack.token("$collections.symboles") if o["valeur"] == v)["origine"] == "fichier"
    ce.masquer(dest.pack, "symboles", v)
    assert next(o for o in dest.pack.token("$collections.symboles") if o["valeur"] == v)["masque"]
    ce.masquer(dest.pack, "symboles", v, False)
    # enregistrée de nouveau, la carte emporte encore l'entrée (elle ne se perd pas au fil des échanges)
    f2 = tmp / f"re_{mode}.yacmcard"; fichiers.write_card(f2, carte, dest.pack, "minimal")
    assert v in {e["valeur"] for e in json.loads(zipfile.ZipFile(f2).read("pack/collections_fichier/symboles.json"))["entrees"]}
    dest.end_session(keep_project=True)

# --- chez un autre, « pack du fichier » : la carte est celle de l'auteur (figée), même si la collection locale a changé
dest = poste(source)
ce.modifier(dest.pack, "symboles", "r", libelle="Autre rouge", image=png("autre.png", "#ffffff"))      # le destinataire a sa propre version de « r »
dest.use_file_pack(fichiers_ecrits["minimal"], "embarque"); dest.start_card_session(fichiers_ecrits["minimal"])
liste = {o["valeur"]: o for o in dest.pack.token("$collections.symboles")}
assert liste["r"]["libelle"] == "Rubis" and liste["r"]["origine"] == "fichier" and liste[v]["libelle"] == "Étoile", liste
assert pixel(rendu(dest.pack, "r")) == "#aa0000" and pixel(rendu(dest.pack, v)) == "#0000ff"
dest.end_session(keep_project=True)
dest.use_file_pack(fichiers_ecrits["minimal"], "installe")
assert next(o for o in dest.pack.token("$collections.symboles") if o["valeur"] == "r")["libelle"] == "Autre rouge"      # « version installée » : la collection locale

# --- un deck
dest = poste(source)
d = tmp / "d.yacmdeck"
fichiers.write_deck(d, {"nom": "D", "ordre": ["a.yacmcard"]}, {"a.yacmcard": carte}, auteur.pack, "minimal")
dest.use_file_pack(d, "installe"); dest.start_deck_session(d)
assert v in [o["valeur"] for o in dest.pack.token("$collections.symboles")] and pixel(rendu(dest.pack, v)) == "#0000ff"

# --- ancienne version de l'application : des écarts rangés dans `collections/` de l'utilisateur sont repris
u = Path(tempfile.mkdtemp()); (u / "collections").mkdir()
(u / "collections" / "symboles.json").write_text(json.dumps({"ajouts": [{"valeur": "perso_ancien", "libelle": "Ancien"}]}), encoding="utf-8")
p = Pack(source, user=u)
assert "perso_ancien" in [o["valeur"] for o in p.token("$collections.symboles")] and (u / "collections_utilisateur" / "symboles.json").is_file() and not (u / "collections").exists()
print("OK")
