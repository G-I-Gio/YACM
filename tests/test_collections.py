"""Collections (listes de choix partagées) : lecture dans le pack, jeton `$collections.x`, écarts de l'utilisateur (ajout, surcharge, masque, ordre, restauration),
droits, rendu des cartes (lien dynamique, entrée masquée gardée), sortie `valeur` d'un texte au choix reliée à une image."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QColor
from yacm_engine import Pack, render_card
from yacm_engine import collections_edition as ce, collections_pack as cp
from yacm_engine.check import check_pack

tmp = Path(tempfile.mkdtemp())
def png(nom, couleur):
    im = QImage(40, 40, QImage.Format_ARGB32); im.fill(QColor(couleur)); f = tmp / nom; im.save(str(f)); return str(f)
def pixel(img, x=60, y=60): return QColor(img.pixel(x, y)).name()

def fabrique(droits=None, autre="Autre…"):
    dossier = Path(tempfile.mkdtemp()) / "cartes_classiques"
    shutil.copytree(ROOT / "exemples" / "cartes_classiques", dossier)
    for n, c in (("rouge.png", "#ff0000"), ("vert.png", "#00ff00"), ("bleu.png", "#0000ff")):
        QImage(40, 40, QImage.Format_ARGB32).save(str(dossier / "images" / n)); im = QImage(40, 40, QImage.Format_ARGB32); im.fill(QColor(c)); im.save(str(dossier / "images" / n))
    col = {"nom": "Symboles", "autre": autre, "entrees": [{"valeur": "r", "libelle": "Rouge", "image": "rouge.png"}, {"valeur": "v", "libelle": "Vert", "image": "vert.png", "texte": "VERT !"}]}
    if droits: col["droits"] = droits
    (dossier / "collections").mkdir()
    (dossier / "collections" / "symboles.json").write_text(json.dumps(col), encoding="utf-8")
    t = json.loads((dossier / "types" / "carte_jeu.json").read_text(encoding="utf-8"))
    t["graphe"]["sym"] = {"noeud": "image_choix", "nom": "Symbole", "entrees": {"options": "$collections.symboles", "defaut": "r", "zone": [0, 0, 100, 100]}, "ui": {"section": "Carte", "ordre": 9}}
    t["graphe"]["sym_txt"] = {"noeud": "texte_choix", "nom": "Symbole texte", "entrees": {"options": "$collections.symboles"}, "ui": {"section": "Carte", "ordre": 10}}
    t["graphe"]["sym2"] = {"noeud": "image_choix", "nom": "Symbole lié", "entrees": {"options": "$collections.symboles", "choix": {"lien": ["sym_txt", "valeur"]}, "zone": [100, 0, 100, 100]}}
    t["pile"] = list(t.get("pile") or t["graphe"].keys()) + [k for k in ("sym", "sym_txt", "sym2") if k not in (t.get("pile") or [])]
    (dossier / "types" / "carte_jeu.json").write_text(json.dumps(t), encoding="utf-8")
    return dossier

def ouvre(dossier, user): return Pack(dossier, user=user)
def rendu(pk, **valeurs):
    carte = {"id": "c", "type": "carte_jeu", "valeurs": {"sym.choix": valeurs.get("sym", "r"), "sym_txt.choix": valeurs.get("txt", "r")}}
    return render_card(carte, pk, 1.0)

# --- lecture du pack, jeton
dossier = fabrique(); user = Path(tempfile.mkdtemp()) / "u"; user.mkdir()
pk = ouvre(dossier, user)
assert not [e for e in pk.errors if "ollection" in e], pk.errors
opts = pk.token("$collections.symboles")
assert [o["valeur"] for o in opts] == ["r", "v", "autre"], opts
assert opts[1]["texte"] == "VERT !" and opts[0]["texte"] == "Rouge" and opts[2].get("libre"), opts
assert pk.token("$collections.inconnue") is None
assert not [e for e in check_pack(pk) if "sym" in e], check_pack(pk)
(dossier / "collections" / "cassee.json").write_text("{}", encoding="utf-8")
assert any("cassee" in e for e in ouvre(dossier, user).errors)                    # collection invalide : signalée, ignorée
(dossier / "collections" / "cassee.json").unlink()

# --- rendu : liste d'images et lien texte -> image (lot 0)
img = rendu(pk, sym="v", txt="v")
assert pixel(img, 50, 50) == "#00ff00", pixel(img, 50, 50)                         # zone du symbole choisi (vert)
assert pixel(img, 150, 50) == "#00ff00", pixel(img, 150, 50)                       # image liée au texte au choix : même valeur
assert pixel(rendu(pk, sym="r", txt="r"), 150, 50) == "#ff0000"

# --- ajout de l'utilisateur
v = ce.ajouter(pk, "symboles", "Étoile Bleue", image=png("etoile.png", "#0000ff"))
assert v.startswith("perso_etoile_bleue_") and len(v) == len("perso_etoile_bleue_") + 6, v
o = pk.token("$collections.symboles")
assert [x["valeur"] for x in o] == ["r", "v", v, "autre"] and o[2]["origine"] == "perso", o
assert pixel(rendu(pk, sym=v, txt=v), 50, 50) == "#0000ff"                         # visible dans le rendu, sans recharger le pack
assert pk.abspath(o[2]["image"]).is_file() and str(user) in str(pk.abspath(o[2]["image"]))
assert not (dossier / "images" / "COLLECTIONS").exists()                          # le pack n'est jamais modifié
assert (user / "collections_utilisateur" / "symboles.json").is_file()
assert pk.collections_version > 0
pk2 = ouvre(dossier, user)                                                         # persistance : une autre ouverture retrouve l'ajout
assert [x["valeur"] for x in pk2.token("$collections.symboles")] == ["r", "v", v, "autre"]
double = ce.ajouter(pk, "symboles", "Étoile Bleue")
assert double != v and double.startswith("perso_etoile_bleue_")                   # valeurs toujours uniques
ce.supprimer(pk, "symboles", double)

# --- surcharge d'une entrée du pack, restauration
ce.modifier(pk, "symboles", "r", libelle="Rubis", image=png("rubis.png", "#aa0000"))
r = pk.token("$collections.symboles")[0]
assert r["libelle"] == "Rubis" and r["modifie"] and r["texte"] == "Rubis", r
assert pixel(rendu(pk, sym="r"), 50, 50) == "#aa0000"
assert json.loads((dossier / "collections" / "symboles.json").read_text())["entrees"][0]["libelle"] == "Rouge"     # fichier du pack intact
ce.restaurer(pk, "symboles", "r")
r = pk.token("$collections.symboles")[0]
assert r["libelle"] == "Rouge" and not r["modifie"] and pixel(rendu(pk, sym="r"), 50, 50) == "#ff0000"
assert not any(p.name.startswith("r-") for p in (user / "images" / "COLLECTIONS" / "symboles").glob("*"))        # l'image copiée est retirée

# --- masquer : disparaît des choix, mais les cartes qui l'utilisent la gardent
ce.masquer(pk, "symboles", "v")
tous = pk.token("$collections.symboles")
assert next(x for x in tous if x["valeur"] == "v")["masque"]
assert "v" not in [x["valeur"] for x in cp.visibles(tous)] and "v" in [x["valeur"] for x in cp.visibles(tous, garder="v")]
assert pixel(rendu(pk, sym="v"), 50, 50) == "#00ff00"                              # carte existante inchangée
ce.masquer(pk, "symboles", "v", False)
assert not next(x for x in pk.token("$collections.symboles") if x["valeur"] == "v")["masque"]

# --- ordre, duplication, suppression
ce.deplacer(pk, "symboles", v, -1)
assert [x["valeur"] for x in pk.token("$collections.symboles")] == ["r", v, "v", "autre"]
ce.deplacer(pk, "symboles", "r", -1)                                                # déjà en tête : sans effet
assert pk.token("$collections.symboles")[0]["valeur"] == "r"
d = ce.dupliquer(pk, "symboles", "v")
liste = [x["valeur"] for x in pk.token("$collections.symboles")]
assert liste.index(d) == liste.index("v") + 1 and pk.token("$collections.symboles")[liste.index(d)]["libelle"] == "Vert (copie)"
assert pk.token("$collections.symboles")[liste.index(d)]["texte"] == "VERT !"
for refus in (lambda: ce.supprimer(pk, "symboles", "v"),                           # entrée du pack : se masque, ne se supprime pas
              lambda: ce.supprimer(pk, "symboles", v, utilisees={v}),               # utilisée par une carte ouverte
              lambda: ce.ajouter(pk, "symboles", "  "), lambda: ce.modifier(pk, "symboles", "nulle", libelle="x"),
              lambda: ce.modifier(pk, "symboles", "autre", libelle="x"), lambda: ce.ajouter(pk, "absente", "x")):
    try: refus(); raise SystemExit("opération refusée attendue")
    except ValueError: pass
ce.supprimer(pk, "symboles", v)
assert v not in [x["valeur"] for x in pk.token("$collections.symboles")]

# --- mise à jour du pack : une entrée retirée du pack disparaît, l'ordre et les masques inconnus sont ignorés
ce.masquer(pk, "symboles", "r")
col = json.loads((dossier / "collections" / "symboles.json").read_text())
col["entrees"] = [e for e in col["entrees"] if e["valeur"] != "r"] + [{"valeur": "n", "libelle": "Nouveau"}]
(dossier / "collections" / "symboles.json").write_text(json.dumps(col), encoding="utf-8")
assert [x["valeur"] for x in ouvre(dossier, user).token("$collections.symboles") if x["valeur"] != d] == ["v", "n", "autre"]

# --- droits
d2 = fabrique(droits={"ajouter": False, "modifier": False, "masquer": False, "supprimer": False}); u2 = Path(tempfile.mkdtemp())
p2 = ouvre(d2, u2)
for refus in (lambda: ce.ajouter(p2, "symboles", "x"), lambda: ce.modifier(p2, "symboles", "r", libelle="x"), lambda: ce.masquer(p2, "symboles", "r"),
              lambda: ce.deplacer(p2, "symboles", "r", 1), lambda: ce.dupliquer(p2, "symboles", "r")):
    try: refus(); raise SystemExit("droit refusé attendu")
    except ValueError: pass
(u2 / "collections_utilisateur").mkdir(); (u2 / "collections_utilisateur" / "symboles.json").write_text(json.dumps({"ajouts": [{"valeur": "x", "libelle": "X"}], "masques": ["r"], "surcharges": {"r": {"libelle": "Z"}}}), encoding="utf-8")
p2 = ouvre(d2, u2)                                                                   # un fichier écrit à la main ne contourne pas les droits
assert [(x["valeur"], x["libelle"], x["masque"]) for x in p2.token("$collections.symboles")] == [("r", "Rouge", False), ("v", "Vert", False), ("autre", "Autre…", False)]
# sans choix « Autre » et sans dossier utilisateur
d3 = fabrique(autre=""); p3 = Pack(d3)
assert [x["valeur"] for x in p3.token("$collections.symboles")] == ["r", "v"]
try: ce.ajouter(p3, "symboles", "x"); raise SystemExit("dossier utilisateur attendu")
except ValueError: pass
print("OK")
