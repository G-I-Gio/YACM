"""Conteneur de blocs : recettes de l'éditeur de type, rendu (taille commune, modes, symboles d'une collection et `@carte`, débordement), éditeur (ajout, copie, ordre, activation, saisie,
symboles), historique (une étape par opération, annuler / rétablir), sélection d'un bloc depuis la carte, collections lues par les blocs (instantané du fichier, refus de supprimer)."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QLineEdit, QToolButton
app = QApplication.instance() or QApplication([])
from yacm_app import ui
from yacm_app.choix_collection import valeurs_utilisees
from yacm_app.workspace import Workspace
from yacm_engine import collections_fichiers as cf, recettes as rc, render_card, types_perso as tp
from yacm_engine.check import check_pack
from yacm_engine.noeuds.conteneur_blocs import lib
from yacm_engine.noeuds.conteneur_blocs.rendu import depart

# --- opérations pures
b = lib.operer([], "add", None, {"m": {"lignes": [{"champs": [{"id": "t", "type": "texte", "defaut": "x"}, {"id": "s", "type": "symboles", "defaut": ["a"]}]}]}}, "m")
assert len(b) == 1 and b[0]["valeurs"] == {"t": "x", "s": ["a"]} and len(b[0]["id"]) == 6
c = lib.operer(b, "copy", b[0]["id"]); assert len(c) == 2 and c[0]["id"] != c[1]["id"] and c[1]["valeurs"] == c[0]["valeurs"] and c[1]["valeurs"] is not c[0]["valeurs"]
assert [x["id"] for x in lib.operer(c, "up", c[1]["id"])] == [c[1]["id"], c[0]["id"]] and lib.operer(c, "up", c[0]["id"]) == c       # le premier ne monte pas
assert not lib.operer(c, "toggle", c[0]["id"])[0]["actif"] and len(lib.operer(c, "del", c[0]["id"])) == 1
assert depart("compact", 100, 3, 10) == (0, 10) and depart("centre", 100, 3, 10) == (50, 10) and depart("reparti", 100, 3, 10) == (0, 60) and depart("reparti", 100, 1, 10) == (50, 10)

tmp = Path(tempfile.mkdtemp())
pack_dir = tmp / "PACKS" / "cartes_classiques"
shutil.copytree(ROOT / "exemples" / "cartes_classiques", pack_dir)
(pack_dir / "collections").mkdir()
(pack_dir / "collections" / "couleurs.json").write_text(json.dumps({"nom": "Couleurs", "autre": "Autre…", "entrees": [
    {"valeur": "c", "libelle": "Coeur", "image": "coeur_grand.png"}, {"valeur": "p", "libelle": "Pique", "image": "pique_grand.png"}]}), encoding="utf-8")
ws = Workspace(user=tmp)
ws.open_pack("cartes_classiques")
pk = ws.pack
nid = tp.dupliquer(pk, "carte_jeu", "Test", "test")

# --- recettes
recettes = rc.charger(pk)
assert {"liste_descriptions", "liste_attaques"} <= set(recettes)
sym = tp.ajouter_element(pk, nid, "collection_images", {"nom": "Symbole", "collection": "couleurs"})          # la couleur de la carte, lue par les blocs
desc = tp.ajouter_element(pk, nid, "liste_descriptions", {"nom": "Descriptions"})
att = tp.ajouter_element(pk, nid, "liste_attaques", {"nom": "Attaques", "collection": "couleurs"})
g = pk.types[nid]["graphe"]
assert g[desc]["noeud"] == g[att]["noeud"] == "conteneur_blocs"
assert g[att]["entrees"]["modeles"]["attaque"]["lignes"][0]["champs"][0]["collection"] == "couleurs"          # identifiant seul, pas le jeton
assert not check_pack(pk), check_pack(pk)
g[att]["entrees"]["zone"] = [20, 400, 300, 300]
g[att]["entrees"]["contexte"] = {"couleur": {"lien": [sym, "valeur"]}}
g[desc]["entrees"]["zone"] = [20, 700, 300, 200]

def bloc(i, modele, **valeurs): return {"id": i, "modele": modele, "actif": True, "valeurs": valeurs}
def rendre(**v):
    return render_card({"type": nid, "valeurs": {f"{att}.blocs": [], f"{desc}.blocs": [], **{k.replace("__", "."): x for k, x in v.items()}}}, pk, with_report=True)
vide, rep0 = rendre()
assert att in [i["key"] for i in rep0.items] and desc in [i["key"] for i in rep0.items]                  # une zone sans bloc reste sélectionnable
a1 = bloc("a1", "attaque", cout=["@carte.couleur", "p"], nom="Griffe", degats="30", texte="Inflige des dégâts.")
img, rep = rendre(**{f"{att}__blocs": [a1]})
assert img != vide and not rep.warnings, rep.warnings
cles = [i["key"] for i in rep.items if i["key"].startswith(att)]
assert cles == [att, f"{att}#a1"], cles                                                                        # une poignée par bloc
img2, _ = rendre(**{f"{att}__blocs": [dict(a1, actif=False)]}); assert img2 == vide                           # bloc désactivé : rien
_, rep = rendre(**{f"{att}__blocs": [bloc("x", "attaque", cout=["zzz"], nom="N", degats="1", texte="")]})
assert any("zzz" in w for w in rep.warnings), rep.warnings
_, rep = rendre(**{f"{desc}__blocs": [bloc(str(i), "description", titre="T", texte="Un texte assez long pour ne pas tenir. " * 12) for i in range(8)]})
assert any("débordent" in w for w in rep.warnings), rep.warnings
for mode in ("compact", "centre", "reparti"):
    g[att]["entrees"]["mode"] = mode
    assert rendre(**{f"{att}__blocs": [a1]})[0] != vide
g[att]["entrees"]["mode"] = "reparti"

# --- éditeur (un modèle avec un séparateur, qui n'a pas d'identifiant)
g[att]["entrees"]["modeles"]["attaque"]["lignes"][0]["champs"].insert(1, {"type": "separateur", "libelle": ""})
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()
ws.create_project("T"); ws.open_project("t")
w.action_new(next(sid for sid, st in ws.styles.items() if st.get("type") == nid))
app.processEvents()
def fw(i=att): return next(f for f in w.panels.fws if getattr(f.ctx, "id", "") == i)
def blocs(i=att): return w.data.val(w.card, f"{i}.blocs", None) or []
assert blocs() == [] and not fw().choix.isVisible()                                                            # un seul modèle : pas de liste de modèles
f = fw(); f._operer("add", None, "attaque"); f._operer("add", None, "attaque"); app.processEvents()
assert len(blocs()) == 2 and len({x["id"] for x in blocs()}) == 2 and len(fw().cadres) == 2
i0, i1 = [x["id"] for x in blocs()]
fw()._operer("down", i0); assert [x["id"] for x in blocs()] == [i1, i0]
fw()._operer("copy", i0); assert len(blocs()) == 3
fw()._operer("toggle", i0); assert not [x for x in blocs() if x["id"] == i0][0]["actif"]
cl = next(c for c in lib.champs(g[att]["entrees"]["modeles"]["attaque"]) if c["id"] == "cout")
fw().changer_symbole(i0, cl, None, "c"); fw().changer_symbole(i0, cl, None, "@carte.couleur")
assert [x for x in blocs() if x["id"] == i0][0]["valeurs"]["cout"] == ["c", "@carte.couleur"]
fw().changer_symbole(i0, cl, 0, None); assert [x for x in blocs() if x["id"] == i0][0]["valeurs"]["cout"] == ["@carte.couleur"]
assert len(fw().cadres[i0].findChildren(QToolButton)) >= 4 + 2                                                  # 4 boutons d'en-tête + symbole + « + »
etat = json.dumps(blocs(), sort_keys=True)
# saisie : plusieurs frappes d'un même champ = une étape ; une opération structurelle = une étape
champ_nom = next(iter(fw().cadres[i0].findChildren(QLineEdit)))
champ_nom.setText("Mor"); champ_nom.setText("Morsure"); app.processEvents()
assert [x for x in blocs() if x["id"] == i0][0]["valeurs"]["nom"] == "Morsure"
# annuler jusqu'au début puis tout rétablir
for _ in range(30): w.action_undo()
app.processEvents(); assert blocs() == [], blocs()
for _ in range(30): w.action_redo()
app.processEvents()
assert [x for x in blocs() if x["id"] == i0][0]["valeurs"]["nom"] == "Morsure" and len(blocs()) == 3
assert [x["id"] for x in fw().blocs] == [x["id"] for x in blocs()]                                             # l'éditeur suit l'annulation

# --- sélection d'un bloc depuis la carte
w.select(f"{att}#{i0}"); app.processEvents()
assert w.sel == att and w.preview.sel == f"{att}#{i0}"
w.select(att); assert w.preview.sel == att

# --- collections lues par les blocs
assert cf.collections_lues(pk, [w.card]) == ["couleurs"]
w.card["valeurs"][f"{att}.blocs"] = [bloc("k", "attaque", cout=["c"], nom="x", degats="1", texte="")]
assert "c" in valeurs_utilisees(w.data, w.card) and "x" in valeurs_utilisees(w.data, w.card)
print("OK")

# --- une ligne qui mêle texte riche, séparateur et autres champs se dessine (le texte riche devient un texte d'une ligne, le séparateur disparaît)
g[att]["entrees"]["modeles"]["attaque"]["lignes"].append({"champs": [{"id": "n", "type": "texte"}, {"id": "r", "type": "texte_riche"}, {"type": "separateur"}]})
img_m, rep_m = rendre(**{f"{att}__blocs": [bloc("m1", "attaque", n="12", r="Un texte", nom="X")]})
assert not any("erreur" in str(w).lower() for w in rep_m.warnings), rep_m.warnings
print("OK mixte")

# --- texte riche à côté d'autres champs : passe à la ligne ; éditeur : boutons Gras / Italique / Souligné
long = "mot " * 40
assert rendre(**{f"{att}__blocs": [bloc("m2", "attaque", n="12", r=long, nom="X")]})[0] != img_m
from yacm_app.widgets import RichEdit
fw()._operer("add", None, "attaque"); app.processEvents()
dernier = blocs()[-1]
ri = fw().cadres[dernier["id"]].findChildren(RichEdit)
assert ri and ri[0].btn_b and ri[0].btn_i and ri[0].btn_u
ri[0].edit.setPlainText("gras"); ri[0].edit.selectAll(); ri[0].btn_b.click(); app.processEvents()
assert any("<b>gras</b>" in str(v) for v in blocs()[-1]["valeurs"].values()), blocs()[-1]["valeurs"]
print("OK riche")

# --- police, taille et couleur propres à un champ (texte et texte riche)
for ch in g[att]["entrees"]["modeles"]["attaque"]["lignes"][-1]["champs"]:
    if ch["type"] in ("texte", "texte_riche"):
        ch.update(police="Police inconnue", taille=1.5, couleur="#aa0000")
img_p, rep_p = rendre(**{f"{att}__blocs": [bloc("m3", "attaque", n="12", r="Un texte", nom="X")]})
assert img_p != img_m and not any("erreur" in str(w).lower() for w in rep_p.warnings), rep_p.warnings
print("OK police")

# --- couleur du texte de l'ensemble des blocs (onglet Style), puis couleur propre à un champ
from yacm_engine import uimodel
assert "peinture" in [s["cle"] for i in uimodel.instances(pk, nid) if i["id"] == att for s in i["styles"]]
for ch in g[att]["entrees"]["modeles"]["attaque"]["lignes"][-1]["champs"]:
    ch.pop("couleur", None)
blocs_m = {f"{att}__blocs": [bloc("m4", "attaque", n="12", r="Un texte", nom="X")]}
avant = rendre(**blocs_m)[0]
g[att]["entrees"]["peinture"] = {"type": "couleur", "couleur": "#00aa00"}
assert rendre(**blocs_m)[0] != avant
print("OK couleur")

# --- robustesse : un bloc d'un modèle retiré reste dans la carte (masqué) ; identifiants toujours uniques
f = fw(); f.blocs.append({"id": "zz", "modele": "disparu", "actif": True, "valeurs": {}}); f._remplir()
assert "zz" not in f.cadres
f._operer("add", None, "attaque"); assert any(b["id"] == "zz" for b in f.blocs) and "zz" not in f.cadres
import secrets
suite = iter(["aaaaaa", "aaaaaa", "bbbbbb"]); vrai = secrets.token_hex; secrets.token_hex = lambda n: next(suite)
try:
    ajoute = lib.operer([{"id": "aaaaaa", "modele": "m", "valeurs": {}}], "add", None, {"m": {"lignes": [{"champs": [{"id": "t", "type": "texte"}]}]}}, "m")
finally:
    secrets.token_hex = vrai
assert [x["id"] for x in ajoute] == ["aaaaaa", "bbbbbb"], ajoute                      # « aaaaaa » existait : tirage suivant
print("OK robustesse blocs")
