"""Nœud « symboles » : rendu d'une rangée (ordre, alignement, maximum, symbole inconnu), recette de l'éditeur de type, widget (ajout, changement, retrait, annulation),
entrées de collection utilisées par une liste de symboles (refus de supprimer, instantané du fichier)."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app import ui
from yacm_app.choix_collection import valeurs_utilisees
from yacm_app.workspace import Workspace
from yacm_engine import render_card, recettes as rc, types_perso as tp
from yacm_engine import collections_fichiers as cf
from yacm_engine.check import check_pack
from yacm_engine.noeuds.symboles.rendu import positions

# --- calcul des positions (pur)
cote, xs = positions([100, 0, 300, 50], 3, 10, "gauche")
assert cote == 50 and xs == [100, 160, 220], (cote, xs)
assert positions([100, 0, 300, 50], 3, 10, "droite")[1][-1] + 50 == 400                  # collée au bord droit
c2, x2 = positions([0, 0, 100, 50], 5, 10, "centre")                                     # trop étroit : le côté diminue
assert c2 == 12.0 and x2[0] == 0 and abs(x2[-1] + c2 - 100) < 1e-6, (c2, x2)

tmp = Path(tempfile.mkdtemp())
pack_dir = tmp / "PACKS" / "cartes_classiques"
shutil.copytree(ROOT / "exemples" / "cartes_classiques", pack_dir)
(pack_dir / "collections").mkdir()
(pack_dir / "collections" / "couleurs.json").write_text(json.dumps({"nom": "Couleurs", "autre": "Autre…", "entrees": [
    {"valeur": "c", "libelle": "Coeur", "image": "coeur_grand.png"}, {"valeur": "p", "libelle": "Pique", "image": "pique_grand.png"},
    {"valeur": "m", "libelle": "Masqué", "image": "pique_grand.png"}]}), encoding="utf-8")
ws = Workspace(user=tmp)
ws.open_pack("cartes_classiques")
pk = ws.pack
nid = tp.dupliquer(pk, "carte_jeu", "Test", "test")

# --- recette
assert "collection_symboles" in rc.charger(pk)
iid = tp.ajouter_element(pk, nid, "collection_symboles", {"nom": "Coûts", "collection": "couleurs"})
inst = pk.types[nid]["graphe"][iid]
assert inst["noeud"] == "symboles" and inst["entrees"]["options"] == "$collections.couleurs", inst
z = inst["entrees"]["zone"]; assert z[2] == 3 * z[3] and 0 < z[3] <= 80, z                                    # trois symboles de large, de taille raisonnable
assert not check_pack(pk), check_pack(pk)
inst["entrees"]["zone"] = [100, 100, 300, 100]

# --- rendu
def rendre(valeur, **reg):
    inst["entrees"].update(reg)
    img, rep = render_card({"type": nid, "valeurs": {f"{iid}.choix": valeur}}, pk, with_report=True)
    return img, rep
vide, _ = rendre([])
deux, rep = rendre(["c", "p"])
assert deux != vide and not rep.warnings, rep.warnings
assert any(i["key"] == iid for i in rep.items)
_, rep = rendre(["c", "zzz"])
assert any("zzz" in x for x in rep.warnings), rep.warnings
_, rep = rendre(["c", "p", "c"], maximum=2)
assert any("2" in x for x in rep.warnings), rep.warnings
a, _ = rendre(["c"], maximum=0, alignement="gauche"); b, _ = rendre(["c"], alignement="droite")
assert a != b

# --- interface
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws); w.show()
ws.create_project("T"); ws.open_project("t")
w.action_new(next(sid for sid, st in ws.styles.items() if st.get("type") == nid))
app.processEvents()
assert w.card.get("type") == nid
def fw(): return next(f for f in w.panels.fws if getattr(f.ctx, "id", "") == iid)
def valeur(): return w.data.val(w.card, f"{iid}.choix", None)
assert fw().cles == [] and not valeur()
f = fw(); f.changer(None, "c"); f.changer(None, "p"); app.processEvents()
assert valeur() == ["c", "p"], valeur()
assert f.rangee.count() == 3                                                       # deux symboles + « + »
f.changer(0, "p"); assert valeur() == ["p", "p"]
f.changer(1, None); assert valeur() == ["p"]
w.action_undo(); app.processEvents()
assert valeur() == ["p", "p"], valeur()
assert fw().cles == ["p", "p"]                                                    # le widget suit l'annulation
w.action_redo(); app.processEvents()
assert valeur() == ["p"]

# --- collection : valeur utilisée, instantané
assert "p" in valeurs_utilisees(w.data, w.card)
w.card["valeurs"][f"{iid}.choix"] = ["c", "p"]
assert {"c", "p"} <= valeurs_utilisees(w.data, w.card)
assert cf.collections_lues(pk, [w.card]) == ["couleurs"]
print("OK")
