"""Lot 3 de la bibliothèque de dégradés : fenêtre unique (modes gestion et choix), grille filtrable (recherche, origine, groupe, étiquette, favoris), détail, favori,
étiquettes, choix depuis le sélecteur de peinture, import avec choix des noms déjà pris, fluidité avec 3000 dégradés."""
import json, os, sys, tempfile, time
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QInputDialog
app = QApplication([])
from yacm_app import dialogs, ui, widgets_peinture
from yacm_app.dialogs import bibliotheque_degrades as bib
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
S = [{"pos": 0, "couleur": "#ff0000"}, {"pos": 1, "couleur": "#0000ff"}]
a = ws.save_degrade({"stops": S}, "Écarlate", meta={"groupe": "Mes rouges", "tags": ["Vif"]})
b = ws.save_degrade({"stops": [{"pos": 0, "couleur": "#112233"}, {"pos": 1, "couleur": "#445566"}]}, "Nocturne", meta={"tags": ["Sombre", "vif"]})
pack_id = next(i for i, e in ws.degrades.items() if e["_origine"] == "DATA")
nb = len(ws.degrades)

def ids(w): return [i for _, i in w.modele.lignes]

# 1. fenêtre de gestion : titre, deux onglets, tout est affiché, bouton Fermer (pas de « Utiliser »)
dlg = dialogs.PalettesDialog(ws)
w = dlg.degrades
assert dlg.windowTitle() == "Bibliothèque de dégradés" and dlg.onglets.count() == 2 and not hasattr(dlg, "b_utiliser")
assert sorted(ids(w)) == sorted(ws.degrades) and w.detail.text() == f"{nb} dégradé(s)"

# 2. filtres
w.recherche.setText("vif")
assert set(ids(w)) >= {a, b} and all("vif" in (ws.degrades[i]["nom"] + " ".join(ws.etiquettes_degrade(i))).lower() for i in ids(w))
w.recherche.setText("")
w.c_origine.setCurrentIndex(w.c_origine.findData("USERDATA"))
assert sorted(ids(w)) == sorted([a, b])
w.c_groupe.setCurrentIndex(w.c_groupe.findText("Mes rouges"))
assert ids(w) == [a]
w.c_groupe.setCurrentIndex(0)
w.c_etiquette.setCurrentIndex(w.c_etiquette.findText("Vif (2)"))
assert sorted(ids(w)) == sorted([a, b]), "une seule graphie par étiquette, comptée sur les deux dégradés"
w.c_etiquette.setCurrentIndex(w.c_etiquette.findText("Sombre (1)"))
assert ids(w) == [b]
w.c_etiquette.setCurrentIndex(0)
w.c_origine.setCurrentIndex(0)
ws.basculer_favori_degrade(pack_id)
w.chk_favoris.setChecked(True)
assert ids(w) == [pack_id]
w.chk_favoris.setChecked(False)
ws.basculer_favori_degrade(pack_id)
w.remplir()

# filtre par teinte (famille de la couleur moyenne) : b est un bleu sombre
ws.save_degrade({"stops": [{"pos": 0, "couleur": "#087840"}, {"pos": 1, "couleur": "#20a060"}]}, "Forêt")
w.remplir()
foret = next(i for i, e in ws.degrades.items() if e["nom"] == "Forêt")
w.c_teinte.setCurrentIndex(w.c_teinte.findData("vert"))
assert foret in ids(w) and a not in ids(w) and b not in ids(w) and all(w.famille(i) == "vert" for i in ids(w))
w.c_teinte.setCurrentIndex(w.c_teinte.findData("bleu"))
assert b in ids(w) and foret not in ids(w)
w.c_teinte.setCurrentIndex(0)
assert foret in ids(w) and b in ids(w)
ws.save_degrade({"stops": [{"pos": 0, "couleur": "#ff0000"}, {"pos": 1, "couleur": "#cc0000"}]}, "Forêt", foret)    # les repères changent : la famille suit
w.remplir(); assert w.famille(foret) == "rouge"
ws.supprimer_degrade(foret); w.remplir()

# 3. sélection, détail, boutons grisés avec la raison
w.selectionner(a)
assert w.ident() == a and "Écarlate" in w.detail.text() and "Mes rouges" in w.detail.text() and "Les miens" in w.detail.text() and "Vif" in w.detail.text()
assert all(bt.isEnabled() for bt in w.boutons.values())
w.selectionner(pack_id)
assert not w.boutons["supprimer"].isEnabled() and not w.boutons["renommer"].isEnabled() and w.boutons["dupliquer"].isEnabled() and w.raison.text()
w.liste.clearSelection()
assert w.ident() is None and not w.b_favori.isEnabled() and w.cibles() == []
w.liste.selectAll()
assert len(w.cibles()) == nb and w.boutons["supprimer"].isEnabled(), "tout sélectionné : les miens peuvent partir"

# 4. favori et étiquettes depuis la fenêtre
w.selectionner(pack_id)
w.b_favori.click()
assert pack_id in ws.favoris_degrades() and w.b_favori.text() == "Retirer des favoris" and w.modele.data(w.modele.index(0)).startswith("★ ")
w.b_favori.click()
assert pack_id not in ws.favoris_degrades()
QInputDialog.getText = staticmethod(lambda *x, **k: ("Chaud, Doré", True))
w.selectionner(pack_id)
w.b_etiquettes.click()
assert ws.etiquettes_perso_degrade(pack_id) == ["Chaud", "Doré"] and "Doré" in w.detail.text()
w.recherche.setText("dore")
assert pack_id in ids(w)
w.recherche.setText("")

# 5. dupliquer / renommer sur la sélection ; nom déjà pris -> fenêtre « nom déjà utilisé »
w.selectionner(a)
w.agir("dupliquer")
assert any(e["nom"] == "Écarlate (copie)" for e in ws.degrades.values())
bib.nom_pris.QMessageBox.exec = lambda self: 0
bib.nom_pris.QMessageBox.clickedButton = lambda self: self.buttons()[1]          # « Choisir un autre nom »
QInputDialog.getText = staticmethod(lambda *x, **k: ("nocturne", True))
w.selectionner(a)
w.agir("renommer")
assert ws.degrades[a]["nom"] == "Écarlate", "refusé : le nom n'a pas changé"

# 6. mode choix : « Utiliser ce dégradé » grisé sans sélection, double-clic et bouton choisissent, Annuler ne choisit rien
dc = dialogs.PalettesDialog(ws, mode="choix")
assert dc.b_utiliser.isEnabled() is False and dc.choix() is None
dc.degrades.selectionner(b)
assert dc.b_utiliser.isEnabled()
dc.b_utiliser.click()
assert dc.choix() == b and dc.result() == 1
dc2 = dialogs.PalettesDialog(ws, mode="choix")
dc2.degrades.choisi.emit(a)
assert dc2.choix() == a
dc3 = dialogs.PalettesDialog(ws, mode="choix")
dc3.reject()
assert dc3.choix() is None

# 7. depuis le sélecteur de peinture : le dégradé choisi s'applique (et passe en tête des récents)
class Faux:
    def __init__(self, *x, **k): self.choix_ = b
    def exec(self): return 1
    def choix(self): return self.choix_
orig = dialogs.PalettesDialog
dialogs.PalettesDialog = lambda data, parent=None, mode="gestion": Faux()
bouton = widgets_peinture.PeintureButton(ws)
recus = []
bouton.changed.connect(recus.append)
bouton._bibliotheque()
dialogs.PalettesDialog = orig
assert recus and recus[-1]["type"] == "degrade" and recus[-1]["nom"] == "Nocturne" and ws.recents_degrades()[0] == b

# 8. import : choix des noms déjà pris (valeur par défaut = renommer)
lus = [{"nom": "Nocturne", "stops": S, "deja": False}, {"nom": "Neuf", "stops": [{"pos": 0, "couleur": "#010203"}, {"pos": 1, "couleur": "#040506"}], "deja": False}]
imp = bib.ImportDegradesDialog(lus, [], None)
assert imp.conflit() == "renommer" and len(imp.choisis()) == 2
imp.c_conflit.setCurrentIndex(imp.c_conflit.findData("remplacer"))
assert imp.conflit() == "remplacer"
r = ws.importer_degrades(imp.choisis(), imp.conflit())
assert r["remplaces"] == 1 and r["ajoutes"] == 1 and ws.degrades[b]["stops"][0]["couleur"] == "#ff0000"

# 9. fluidité : 3000 dégradés
d = Path(ws.pack.user) / "degrades"
for n in range(3000):
    (d / f"gros{n}.json").write_text(json.dumps({"id": f"gros{n}", "nom": f"Dégradé {n:04d}", "ordre": 600, "stops": [{"pos": 0, "couleur": f"#{n % 256:02x}0000"}, {"pos": 1, "couleur": "#ffffff"}],
                                                  "groupe": f"Série {n // 100}", "tags": [f"t{n % 7}"]}), encoding="utf-8")
ws.pack.reload()
t0 = time.time()
g = dialogs.PalettesDialog(ws)
g.show(); app.processEvents()
assert time.time() - t0 < 8, f"ouverture trop lente : {time.time() - t0:.1f} s"
assert len(g.degrades.modele._icones) < 300, len(g.degrades.modele._icones)
t0 = time.time()
g.degrades.recherche.setText("serie 12")
g.degrades.recherche.setText("")
t0 = time.time()
g.degrades.c_teinte.setCurrentIndex(g.degrades.c_teinte.findData("rouge"))
assert 0 < g.degrades.modele.rowCount() < 3000 and time.time() - t0 < 6, f"filtre de teinte trop lent : {time.time() - t0:.1f} s"
g.degrades.c_teinte.setCurrentIndex(0)
assert g.degrades.c_groupe.count() > 30 and g.degrades.c_etiquette.count() > 7
assert time.time() - t0 < 6 and g.degrades.modele.rowCount() > 0
g.close()
print("OK ui_bibliotheque_degrades")
