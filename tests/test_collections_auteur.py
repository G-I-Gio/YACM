"""Collections côté auteur du pack : créer, régler (nom, « Autre », droits), entrées (ajout, modification, ordre, copie, suppression), refus sur un pack livré et pour une collection lue."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QColor
from yacm_engine import Pack, collections_auteur as ca, collections_edition as ce

tmp = Path(tempfile.mkdtemp())
def png(nom, couleur):
    im = QImage(30, 30, QImage.Format_ARGB32); im.fill(QColor(couleur)); f = tmp / nom; im.save(str(f)); return str(f)

user = tmp / "USERDATA"
dossier = user / "PACKS" / "cartes_classiques"
shutil.copytree(ROOT / "exemples" / "cartes_classiques", dossier)
pack = Pack(dossier, user=user / "DONNEES" / "cartes_classiques"); (user / "DONNEES" / "cartes_classiques").mkdir(parents=True, exist_ok=True)
assert ca.modifiable(pack)
livre = Pack(ROOT / "exemples" / "cartes_classiques", user=user / "DONNEES" / "x")
assert not ca.modifiable(livre)
for f in (lambda: ca.creer_collection(livre, "X"), lambda: ca.ajouter(livre, "x", "A")):
    try: f(); raise SystemExit("pack livré : refus attendu")
    except ValueError: pass

# --- collection : création, doublon de nom, réglages
cid = ca.creer_collection(pack, "Énergies du jeu", "Les énergies.", autre="Autre…", droits={"supprimer": False})
assert cid == "energies_du_jeu" and pack.collection(cid)["droits"] == {"ajouter": True, "modifier": True, "masquer": True, "supprimer": False}
assert ca.creer_collection(pack, "Énergies du jeu") == "energies_du_jeu_2"
try: ca.creer_collection(pack, "  "); raise SystemExit("nom vide : refus attendu")
except ValueError: pass
ca.reglages_collection(pack, cid, nom="Énergies", autre="", droits={"ajouter": False, "modifier": True, "masquer": True, "supprimer": True})
c = pack.collection(cid)
assert c["nom"] == "Énergies" and c["autre"] == "" and not c["droits"]["ajouter"], c
assert json.loads((dossier / "collections" / f"{cid}.json").read_text(encoding="utf-8"))["droits"]["ajouter"] is False

# --- entrées
v1 = ca.ajouter(pack, cid, "Feu", image=png("f.png", "#ff0000"))
v2 = ca.ajouter(pack, cid, "Feu", texte="FEU2")
assert (v1, v2) == ("feu", "feu_2") and [e["valeur"] for e in pack.collection(cid)["entrees"]] == ["feu", "feu_2"]
e1 = pack.collection(cid)["entrees"][0]
assert e1["origine"] == "pack" and pack.abspath(e1["image"]).is_file() and str(dossier) in str(pack.abspath(e1["image"]))
ancienne = pack.abspath(e1["image"])
ca.modifier(pack, cid, v1, libelle="Flamme", texte="FLAMME", image=png("g.png", "#00ff00"))
e1 = pack.collection(cid)["entrees"][0]
assert e1["valeur"] == "feu" and e1["libelle"] == "Flamme" and e1["texte"] == "FLAMME" and not ancienne.exists() and pack.abspath(e1["image"]).is_file()
ca.modifier(pack, cid, v1, texte="")
assert pack.collection(cid)["entrees"][0]["texte"] == "Flamme"                          # texte vide : le nom
copie = ca.dupliquer(pack, cid, v1)
assert [e["valeur"] for e in pack.collection(cid)["entrees"]] == ["feu", copie, "feu_2"]
ca.deplacer(pack, cid, v2, -1)
assert [e["valeur"] for e in pack.collection(cid)["entrees"]] == ["feu", "feu_2", copie]
ca.deplacer(pack, cid, "feu", -1)                                                       # aux extrémités : sans effet
assert pack.collection(cid)["entrees"][0]["valeur"] == "feu"
try: ca.supprimer(pack, cid, v2, utilisees={v2}); raise SystemExit("entrée utilisée : refus attendu")
except ValueError: pass
ca.supprimer(pack, cid, copie)
assert copie not in [e["valeur"] for e in pack.collection(cid)["entrees"]]
try: ca.ajouter(pack, cid, " "); raise SystemExit("nom vide : refus attendu")
except ValueError: pass
try: ca.modifier(pack, cid, "inconnue", libelle="x"); raise SystemExit("entrée inconnue : refus attendu")
except ValueError: pass
assert not [e for e in pack.errors if "ollection" in e], pack.errors

# --- l'utilisateur du pack garde ses écarts, par-dessus les entrées de l'auteur
try: ce.ajouter(pack, cid, "Perso"); raise SystemExit("droit « ajouter » retiré : refus attendu")
except ValueError: pass

# --- suppression de la collection : refusée si un élément la lit
tid = next(iter(pack.types))
t = pack.types[tid]
t["graphe"]["lecteur"] = {"noeud": "image_choix", "nom": "Lecteur", "entrees": {"options": f"$collections.{cid}#sans_autre", "zone": [0, 0, 10, 10]}}
assert ca.lecteurs(pack, cid) == [(tid, "Lecteur")], ca.lecteurs(pack, cid)
try: ca.supprimer_collection(pack, cid); raise SystemExit("collection lue : refus attendu")
except ValueError: pass
del t["graphe"]["lecteur"]
ca.supprimer_collection(pack, cid)
assert cid not in pack.collections_def and not (dossier / "collections" / f"{cid}.json").exists()
print("OK")
