"""Lot 2 de la bibliothèque de dégradés : liste cherchable du sélecteur (sections, recherche sans accents, favoris, récents, clavier, clic droit, étiquettes,
fluidité avec 3000 dégradés)."""
import json, os, sys, tempfile, time
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication, QInputDialog
app = QApplication([])
from yacm_app import ui, widgets_peinture
from yacm_app.liste_degrades import ListeDegrades
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
S = [{"pos": 0, "couleur": "#ff0000"}, {"pos": 1, "couleur": "#0000ff"}]
a = ws.save_degrade({"stops": S}, "Écarlate", meta={"groupe": "Mes rouges", "tags": ["Vif"]})
b = ws.save_degrade({"stops": [{"pos": 0, "couleur": "#112233"}, {"pos": 1, "couleur": "#445566"}]}, "Nocturne")
pack_id = next(i for i, e in ws.degrades.items() if e["_origine"] == "DATA")
nb = len(ws.degrades)

def titres(l): return [v for g, v in l.modele.lignes if g == "titre"]
def ids(l): return [v for g, v in l.modele.lignes if g == "degrade"]

# 1. sans recherche : Favoris / Récents (quand il y en a), puis les groupes, chacun dans son origine
l = ListeDegrades(ws)
assert "Favoris" not in titres(l) and "Récents" not in titres(l)
assert titres(l)[0] == "Dégradés du pack" and "Mes rouges" in titres(l) and "Mes dégradés" in titres(l), titres(l)
assert titres(l).index("Dégradés du pack") < titres(l).index("Mes rouges") and sorted(ids(l)) == sorted(ws.degrades)
assert l.etat.text() == f"{nb} dégradé(s)" and l.identifiant_courant() == ids(l)[0], "première ligne choisissable sélectionnée"
ws.basculer_favori_degrade(b); ws.noter_degrade(a); ws.noter_degrade(pack_id)
l = ListeDegrades(ws)
assert titres(l)[:2] == ["Favoris", "Récents"] and l.modele.lignes[1] == ("degrade", b) and l.modele.lignes[3:5] == [("degrade", pack_id), ("degrade", a)], l.modele.lignes[:6]
assert l.modele.data(l.modele.index(1)).startswith("★ ") and not l.modele.data(l.modele.index(4)).startswith("★ ")
assert l.modele.flags(l.modele.index(0)) == Qt.ItemIsEnabled, "un titre ne se choisit pas"

# 2. recherche : à plat, sans accents ni casse, mots multiples, étiquettes, groupes ; aucun résultat
l.recherche.setText("ECARLATE")
assert ids(l) == [a] and not titres(l) and l.etat.text() == "1 dégradé(s)"
l.recherche.setText("rouges vif")
assert ids(l) == [a]
l.recherche.setText("zzzzzz")
assert ids(l) == [] and l.identifiant_courant() is None and "Aucun" in l.etat.text()
l.recherche.setText("")
assert len(ids(l)) >= nb

# 3. clavier dans le champ de recherche
def touche(w, k):
    ev = QKeyEvent(QEvent.KeyPress, k, Qt.NoModifier)
    return l.eventFilter(l.recherche, ev)
l.recherche.setText("")
premier = l.identifiant_courant()
assert touche(l, Qt.Key_Down) and l.identifiant_courant() != premier
assert touche(l, Qt.Key_Up) and l.identifiant_courant() == premier
for _ in range(500):
    touche(l, Qt.Key_Down)                                                       # la sélection s'arrête à la dernière ligne
assert l.identifiant_courant() == ids(l)[-1]
touche(l, Qt.Key_PageUp); touche(l, Qt.Key_PageDown)
pris = []
l.choisi.connect(pris.append)
assert touche(l, Qt.Key_Return) and pris == [l.identifiant_courant()]
l.recherche.setText("nocturne"); touche(l, Qt.Key_Return)
assert pris[-1] == b
l.recherche.setText("zzzzzz"); n = len(pris); touche(l, Qt.Key_Return)
assert len(pris) == n, "Entrée sans résultat : rien n'est choisi"

# 4. clic droit : favori pour tous, actions des miens, étiquettes pour tous
choix = {}
ListeDegrades._afficher = staticmethod(lambda menu, pos: next((x for x in menu.actions() if x.text() == choix["t"]), None))
vues = []
def clic(did, texte):
    l.recherche.setText("")
    i = next(k for k, (g, v) in enumerate(l.modele.lignes) if v == did)
    l.vue.indexAt = lambda pos, i=i: l.modele.index(i)                            # le clic tombe sur cette ligne
    choix["t"] = texte
    l._menu_contextuel(l.vue.rect().center())
l.demande.connect(lambda act, did: vues.append((act, did)))
clic(pack_id, "Ajouter aux favoris" if pack_id not in ws.favoris_degrades() else "Retirer des favoris")
assert pack_id in ws.favoris_degrades() and titres(l)[0] == "Favoris"
clic(pack_id, "Retirer des favoris")
assert pack_id not in ws.favoris_degrades()
for texte, att in (("Modifier…", "modifier"), ("Renommer…", "renommer"), ("Supprimer…", "supprimer"), ("Étiquettes…", "etiquettes")):
    clic(a, texte); assert vues[-1] == (att, a)
vues.clear()
clic(pack_id, "Étiquettes…"); assert vues == [("etiquettes", pack_id)]
clic(pack_id, "Renommer…"); assert vues == [("etiquettes", pack_id)], "pas de renommage d'un dégradé du pack (action absente)"

# 5. étiquettes depuis le sélecteur : les miens dans le fichier, ceux du pack en privé
bouton = widgets_peinture.PeintureButton(ws)
QInputDialog.getText = staticmethod(lambda *x, **k: ("Chaud,  chaud , Doré, ", True))
bouton._gerer("degrade", "etiquettes", a)
assert ws.degrades[a]["tags"] == ["Chaud", "Doré"]
bouton._gerer("degrade", "etiquettes", pack_id)
assert ws.etiquettes_perso_degrade(pack_id) == ["Chaud", "Doré"] and pack_id in ws.chercher_degrades("dore") and "tags" not in json.loads(Path(ws.degrades[pack_id]["_chemin"]).read_text(encoding="utf-8"))

# 6. fluidité : 3000 dégradés, recherche et affichage rapides, pastilles dessinées seulement pour les lignes visibles
d = Path(ws.pack.user) / "degrades"
for n in range(3000):
    (d / f"gros{n}.json").write_text(json.dumps({"id": f"gros{n}", "nom": f"Dégradé {n:04d}", "ordre": 600, "stops": [{"pos": 0, "couleur": f"#{n % 256:02x}0000"}, {"pos": 1, "couleur": "#ffffff"}],
                                                  "groupe": f"Série {n // 100}", "tags": [f"t{n % 7}"]}), encoding="utf-8")
ws.pack.reload()
t0 = time.time()
g = ListeDegrades(ws)
g.show(); app.processEvents()
assert time.time() - t0 < 6, f"ouverture trop lente : {time.time() - t0:.1f} s"
assert len(g.modele._icones) < 250, f"{len(g.modele._icones)} pastilles dessinées"
t0 = time.time()
g.recherche.setText("serie 12 t3")
assert 0 < len(ids(g)) < 200 and all("t3" in ws.degrades[i].get("tags", []) for i in ids(g)), len(ids(g))
g.recherche.setText("0042")
assert ids(g) and ws.degrades[ids(g)[0]]["nom"] == "Dégradé 0042"
assert time.time() - t0 < 4, f"recherche trop lente : {time.time() - t0:.1f} s"
g.close()

# 7. menu complet de la pastille avec la liste, et couleur seule sans liste
vu = {}
widgets_peinture._MenuPeinture.exec = lambda self, *x: vu.setdefault("m", self) and None
bouton._menu()
assert any(hasattr(x, "defaultWidget") and isinstance(x.defaultWidget(), ListeDegrades) for x in vu["m"].actions())
vu.clear()
seul = widgets_peinture.PeintureButton(ws, couleur_seule=True)
seul._menu()
assert not any(hasattr(x, "defaultWidget") and isinstance(x.defaultWidget(), ListeDegrades) for x in vu["m"].actions())
print("OK ui_liste_degrades")
