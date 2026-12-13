"""Types personnels dans l'interface : fenêtre « Types personnels… », menu « Nouvelle carte », création et réouverture d'une carte, suppression, type mis de côté."""
import json, os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox
app = QApplication.instance() or QApplication([])
from yacm_app.ui import MainWindow, apply_theme
from yacm_app.workspace import Workspace
from yacm_app.dialogs import TypesPersoDialog

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
apply_theme(app, tmp / "cache")
w = MainWindow(ws)
assert ws.types_perso() == [] and ("equipement", "Équipement") in [(t, n) for t, n in ws.types_copiables()] or ws.types_copiables()
dlg = TypesPersoDialog(ws)
dlg.chk_ouvrir.setChecked(False)                  # (les copies de ce test ne doivent pas fermer la fenêtre ni ouvrir l'éditeur)
assert dlg.liste.count() == 0 and not dlg.b_del.isEnabled() and dlg.src.count() >= 5 and "Aucun" in dlg.detail.text()

# copier : nom demandé, type créé, sélectionné, détail affiché
QInputDialog.getText = staticmethod(lambda *a, **k: ("Équipement du MJ", True))
dlg.src.setCurrentIndex(dlg.src.findData("equipement"))
dlg._copier()
assert dlg.cree.startswith("equipement_du_mj_") and dlg.liste.count() == 1 and dlg.b_del.isEnabled()
assert "copie de equipement" in dlg.liste.item(0).text() and "Compatible avec" in dlg.detail.text()
assert dlg.cree in ws.types and ws.types[dlg.cree]["nom"] == "Équipement du MJ"
assert (ws.pack.user / "types_perso" / dlg.cree / "type.json").exists()

# une seule variante : liste des variantes du type choisi, nom proposé = type — variante
dlg.src.setCurrentIndex(dlg.src.findData("tresor"))
assert dlg.var.count() == 4 and dlg.var.itemData(0) is None and dlg.var.itemData(1) in ws.variants_of("tresor"), dlg.var.count()
vues = []
QInputDialog.getText = staticmethod(lambda *a, **k: (vues.append(k.get("text")) or ("Mon trésor", True)))
dlg.var.setCurrentIndex(1)
dlg._copier()
assert "—" in vues[0] and dlg.cree.startswith("mon_tresor_") and len([s for s in ws.styles.values() if s.get("type") == dlg.cree]) == 1
ws.supprimer_type_perso(dlg.cree); dlg.remplir()
dlg.cree = next(i["id"] for i in ws.types_perso() if i["id"].startswith("equipement_du_mj_"))

# nom vide ou annulé : rien de créé
QInputDialog.getText = staticmethod(lambda *a, **k: ("  ", True)); dlg._copier()
QInputDialog.getText = staticmethod(lambda *a, **k: ("x", False)); dlg._copier()
assert dlg.liste.count() == 1

# export puis import par la fenêtre : un second type (l'identifiant d'origine est pris : identifiant neuf)
from PySide6.QtWidgets import QFileDialog
fexp = str(tmp / "partage.yacmtype")
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (fexp, ""))
QMessageBox.information = staticmethod(lambda *a, **k: None)
dlg.liste.setCurrentRow(0)
assert dlg.b_exp.isEnabled()
dlg._exporter()
assert Path(fexp).is_file()
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (fexp, ""))
avant_ids = {i["id"] for i in ws.types_perso()}
dlg._importer()
assert dlg.cree not in avant_ids and dlg.liste.count() == 2 and ws.types[dlg.cree]["nom"] == "Équipement du MJ"
ws.supprimer_type_perso(dlg.cree); dlg.remplir()
dlg.cree = next(i["id"] for i in ws.types_perso() if i["id"].startswith("equipement_du_mj_"))

# menu « Nouvelle carte » : le nouveau type y est
w._fill_new_menu()
noms = [a.text() for a in w.new_menu.actions()]
assert "Équipement du MJ" in noms, noms
# nouvelle carte de ce type, enregistrée dans un projet puis relue
sid = ws.variants_of(dlg.cree)[0]
ws.create_project("Essai"); ws.open_project("essai")
carte = ws.new_card(sid)
assert carte["type"] == dlg.cree
f = ws.project / "c1.yacmcard"
ws.save_card(carte, f)
assert ws.load_card(f)["type"] == dlg.cree

# type mis de côté (nœud inconnu) : le menu ne le propose plus, la carte s'ouvre avec le type d'origine, la fenêtre l'affiche grisé
fj = ws.pack.user / "types_perso" / dlg.cree / "type.json"
d = json.loads(fj.read_text(encoding="utf-8")); d["graphe"]["intrus"] = {"noeud": "inexistant"}
fj.write_text(json.dumps(d), encoding="utf-8")
ws.pack.reload()
assert dlg.cree not in ws.types
w._fill_new_menu()
assert "Équipement du MJ" not in [a.text() for a in w.new_menu.actions()]
assert ws.load_card(f)["type"] == "equipement"
dlg.remplir()
assert dlg.liste.count() == 1 and "indisponible" in dlg.liste.item(0).text() and "inexistant" in dlg.detail.text()

# suppression (confirmation) : fichiers retirés
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
dlg._supprimer()
assert dlg.liste.count() == 0 and not fj.exists() and not fj.parent.exists()
w.dirty = False

# ======================================================================== éditeur de type
ws2 = Workspace(user=tmp / "u2")
w2 = MainWindow(ws2)
w2._maj_actions_editeur()
assert not w2.act_ed_toggle.isEnabled() and "Passer en mode" in w2.act_ed_toggle.text()          # carte du pack : pas d'éditeur
nid = ws2.dupliquer_type("equipement", "Mon équipement")
sid = ws2.variants_of(nid)[0]
w2.action_new(sid)
w2._maj_actions_editeur()
assert w2.card["type"] == nid and w2.act_ed_toggle.isEnabled() and "Passer en mode" in w2.act_ed_toggle.text()
w2.action_editeur_demarrer()
assert w2.editeur == {"type": nid, "variante": sid}, w2.editeur
assert not w2.bandeau.isHidden() and "modèle" in w2.bandeau_txt.text()
assert w2.act_ed_toggle.isEnabled() and "Quitter le mode" in w2.act_ed_toggle.text()
assert not any(w2.card["verrous"].values()) and "ÉDITEUR" in w2.windowTitle()
# modifier le texte par défaut du titre, enregistrer (Ctrl+S = enregistrer dans le modèle, rien dans un projet)
w2.card["valeurs"]["titre.texte"] = "TITRE PAR DÉFAUT"; w2.dirty = True
assert w2.action_save() is True and not w2.dirty and ws2.project is None
assert ws2.new_card(sid)["valeurs"]["titre.texte"] == "TITRE PAR DÉFAUT"
# ajouter un élément par la bibliothèque (la fenêtre est remplacée par une réponse toute faite)
import yacm_app.fenetre.editeur_type as uimod
from yacm_engine import types_perso as tp
from PySide6.QtWidgets import QDialog


def biblio(recette, reponses):
    class Faux:
        def __init__(self, recettes, parent=None, contexte=None, data=None):
            assert {"texte_riche", "texte_libre", "pastille", "rectangle", "image_fixe"} <= set(recettes)
            self.recette, self.reponses = recette, reponses
        def exec(self):
            return QDialog.Accepted
    uimod.BibliothequeDialog = Faux


w2.card["valeurs"]["titre.texte"] = "TITRE 2"; w2.dirty = True                        # enregistré avant la modification de structure
biblio("texte_riche", {"nom": "Légende"})
w2.action_editeur_ajouter()
assert ws2.types[nid]["graphe"]["legende"]["noeud"] == "flux_texte" and "legende.texte" in w2.card["valeurs"] and w2.editeur is not None
assert any(f.ctx.id == "legende" and f.kind == "champ" for f in w2.panels.fws), "le champ de l'élément est dans l'onglet Contenu"
assert w2.card["valeurs"]["legende.zone"] and w2.data.calques(nid)["legende"]       # on peut le déplacer : sa zone existe sur la carte
g = w2.geom_of("legende")
assert g is not None and not w2.is_locked("legende"), g          # déplaçable : géométrie connue et calque libre
assert not w2.b_obj_txt.isEnabled() and not w2.b_obj_img.isEnabled()               # les objets libres sont réservés aux cartes ordinaires
biblio("texte_libre", {"nom": "Titre bis"})
w2.action_editeur_ajouter()
assert ws2.types[nid]["graphe"]["titre_bis"]["noeud"] == "texte_ajuste" and w2.card["valeurs"]["titre_bis.zone"]
assert any(f.ctx.id == "titre_bis" and f.kind == "champ" for f in w2.panels.fws)
biblio("pastille", {"nom": "Valeur", "image": ""})
w2.action_editeur_ajouter()
assert "valeur" in ws2.types[nid]["graphe"] and w2.card["valeurs"]["valeur.zone"]
assert any(f.ctx.id == "valeur" and f.kind == "champ" for f in w2.panels.fws) and w2.geom_of("valeur") is not None
# une image ajoutée : un redimensionnement rapide à la souris (rapport de rendu en retard sur la zone) ne déforme pas la zone ; verrouillable
import tempfile
from PySide6.QtGui import QImage
png = Path(tempfile.mkdtemp()) / "i.png"; QImage(80, 40, QImage.Format_ARGB32).save(str(png))
biblio("image_fixe", {"nom": "Logo", "image": str(png)})
w2.action_editeur_ajouter()
w2.render_now() if hasattr(w2, "render_now") else w2._do_render()
z0 = list(w2.card["valeurs"]["logo.zone"])
x0, y0, l0, h0 = w2.card["valeurs"]["logo.zone"]
w2.card["valeurs"]["logo.zone"] = [x0, y0, round(l0 * 1.5), round(h0 * 1.5)]            # un pas de glissement déjà appliqué, pas encore rendu
cx, cy, ww, hh, rot = w2.geom_of("logo")
w2._geometry_from_preview("logo", {"cx": cx, "cy": cy, "w": ww * 2, "h": hh * 2, "rot": rot}, False)     # le rapport affiche encore l'ancienne taille
assert w2.card["valeurs"]["logo.zone"][2:] == [round(ww * 2), round(hh * 2)], w2.card["valeurs"]["logo.zone"]
w2.is_locked("logo")
biblio("image_au_choix", {"nom": "Emblème", "options": [str(png)]})
w2.action_editeur_ajouter()
assert w2.card["valeurs"]["embleme.zone"] and "embleme" in w2.data.calques(nid) and "embleme" in w2.card["verrous"] and w2.geom_of("embleme") is not None
biblio("image_activable", {"nom": "Sceau", "image": str(png)})
w2.action_editeur_ajouter()
assert any(f.ctx.id == "sceau" and f.kind == "champ" and f.ctx.spec["cle"] == "actif" for f in w2.panels.fws), "la case d'activation est dans l'onglet Contenu"
fw = next(f for f in w2.panels.fws if f.ctx.id == "sceau" and f.ctx.spec["cle"] == "actif")
assert fw.visible and fw.widget.isChecked() is not None
fw.widget.setChecked(False)
assert w2.card["valeurs"]["sceau.actif"] is False, "la case dans Contenu écrit l'état de l'élément"
fw.widget.setChecked(True)
# tables : un sélecteur numérique borné par les clés de la table, et la ligne grisée de l'élément calculé dans Contenu
biblio("champ_sans_affichage", {"nom": "Combat"})
w2.action_editeur_ajouter()
biblio("ligne_table", {"nom": "Jets", "element": "combat", "saisie": "numerique",
                       "table": {"colonnes": ["a", "b"], "lignes": [{"cle": "3", "valeurs": ["1", "2"]}, {"cle": "7", "valeurs": ["3", "4"]}]}})
w2.action_editeur_ajouter()
fc = next(f for f in w2.panels.fws if f.ctx.id == "combat" and f.kind == "champ")
assert fc.spin.minimum() == 3 and fc.spin.maximum() == 7 and w2.card["valeurs"]["combat.valeur"] == "3", "le sélecteur numérique est borné par les clés"
assert any(f.ctx.id == "jets" and f.ctx.spec["widget"] == "info" and not f.widget.isEnabled() for f in w2.panels.fws), "ligne grisée, non modifiable"
fc.spin.setValue(7)
assert w2.card["valeurs"]["combat.valeur"] == 7 and w2.report is not None
fx = next(f for f in w2.panels.fws if f.ctx.id == "embleme" and f.kind == "champ")
assert fx._apercu is not None and not fx.combo.itemIcon(0).isNull() and fx._apercu.pixmap() is not None and not fx._apercu.pixmap().isNull(), "aperçu de l'image choisie à côté du champ"
biblio("rectangle", {"nom": "Bande"})
w2.action_editeur_ajouter()
assert w2.card["valeurs"]["bande.rect"] and w2.geom_of("bande") is not None
# restaurer une version précédente : on choisit « avant ajout Bande » ; la bande disparaît, le reste est intact
versions = ws2.versions_du_type(nid)
assert versions and len(versions) <= 10
class FauxV:
    def __init__(self, v, parent=None):
        self.choisie = next(x["nom"] for x in v if "ajout bande" in x["motif"])
    def exec(self):
        return QDialog.Accepted
uimod.VersionsDialog = FauxV
w2.action_editeur_restaurer()
g2 = ws2.types[nid]["graphe"]
assert "bande" not in g2 and "valeur" in g2 and "legende" in g2 and "titre_bis" in g2 and w2.editeur is not None
assert ws2.versions_du_type(nid)[0]["motif"].startswith("avant restauration")
# supprimer un élément : choix dans une liste, confirmation
blocs = ws2.blocs_du_type(nid)
assert any(b[0] == "legende" for b in blocs)
QInputDialog.getItem = staticmethod(lambda *a, **k: ([b[1] for b in blocs if b[0] == "legende"][0], True))
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
w2.action_editeur_supprimer()
assert "legende" not in ws2.types[nid]["graphe"] and w2.editeur is not None and "titre_bis" in ws2.types[nid]["graphe"]
assert not any(f.ctx.id == "legende" for f in w2.panels.fws), "le champ du bloc supprimé disparaît"
# engrenage : « Titre bis » devient définitif (texte et position), renommé, calque déverrouillé ; il reste modifiable dans l'éditeur seulement
from PySide6.QtWidgets import QToolButton
lst = [b for b in w2.findChildren(QToolButton) if b.text() == "⚙"]
assert len(lst) == len(ws2.blocs_du_type(nid)) >= 4, "l'onglet Contenu de l'éditeur liste les éléments avec leur engrenage"
class FauxE:
    def __init__(self, info, parent=None, tables_pack=None, data=None):
        assert info["nom"] == "Titre bis" and set(info["categories"]) >= {"contenu", "calque"} and info["fixe"] == [] and info["verrou"] is True, info
        self.supprimer, self.reglages = False, {"nom": "Titre fixe", "fixe": ["contenu", "calque"], "verrou": False}
    def exec(self):
        return QDialog.Accepted
from yacm_app.dialogs import ElementDialog as _ED
d_reel = _ED(ws2.lire_element(nid, "titre_bis", sid))                 # la vraie fenêtre : textes affichés listés, seuls les changements sont rendus
assert "texte" in d_reel.libelles and d_reel.libelles["texte"][0].placeholderText()
d_reel.libelles["texte"][0].setText("Titre de la carte"); d_reel._ok()
assert d_reel.reglages["libelles"] == {"texte": "Titre de la carte"} and "emplacement_actif" not in d_reel.reglages, d_reel.reglages
d_reel2 = _ED(ws2.lire_element(nid, "titre_bis", sid)); d_reel2._ok()
assert "libelles" not in d_reel2.reglages
uimod.ElementDialog = FauxE
w2.action_editeur_element("titre_bis")
inst = ws2.types[nid]["graphe"]["titre_bis"]
assert inst["nom"] == "Titre fixe" and inst["fixe"] == ["contenu", "calque"]
assert all(st["verrous"]["titre_bis"] is False for st in tp.styles_du_type(ws2.pack, nid).values() if st.get("variante"))
assert any(f.ctx.id == "titre_bis" and f.kind == "champ" for f in w2.panels.fws), "toujours modifiable dans l'éditeur"
assert "titre_bis" in ws2.calques(nid)
# panneau des éléments : flèches (ordre de dessin) et clic (sélection sur la carte)
avant = [b[0] for b in ws2.blocs_du_type(nid)]
assert len([b for b in w2.findChildren(QToolButton) if b.text() == "▲"]) == len(avant)
w2.action_editeur_deplacer_element("titre_bis", -1)
apres = [b[0] for b in ws2.blocs_du_type(nid)]
assert apres != avant and apres.index("titre_bis") == avant.index("titre_bis") - 1, (avant, apres)
from PySide6.QtWidgets import QPushButton
noms = [b.text() for b in w2.findChildren(QPushButton) if b.toolTip().startswith("Sélectionner")]
assert noms == [b[1] for b in ws2.blocs_du_type(nid)], "la liste affichée suit le nouvel ordre"
assert len({b.width() for b in w2.findChildren(QToolButton) if b.text() in ("▲", "▼", "⚙", "🗑")}) <= 1, "boutons de taille identique"
w2.action_editeur_selectionner("titre_bis")
assert w2.sel == "titre_bis" and w2.tabs.currentIndex() == 2
w2.action_editeur_quitter()
assert not any(f.ctx.id == "titre_bis" and f.kind == "champ" for f in w2.panels.fws), "définitif : plus de champ sur une carte ordinaire"
assert "titre_bis" not in ws2.calques(nid) and "titre" in ws2.calques(nid)
assert "titre_bis.zone" in w2.card["valeurs"]        # la valeur par défaut reste portée par le style : l'élément s'affiche
w2.action_editeur_demarrer()
assert any(f.ctx.id == "titre_bis" and f.kind == "champ" for f in w2.panels.fws) and "titre_bis" in ws2.calques(nid)
# les boutons du bandeau (visibles) font enregistrer / quitter
btns = [b.text() for b in w2.bandeau.findChildren(type(w2.b_status_undo))]
assert "Quitter l'éditeur" in btns and any(t.startswith(("Enregistrer dans le modèle", "✓")) for t in btns) and "＋ Ajouter un élément…" in btns, btns
assert [a.text() for a in w2.b_bandeau_autres.menu().actions()] == ["Supprimer un élément…", "Restaurer une version…"]            # actions rares : dans le menu
assert next(b for b in w2.bandeau.findChildren(type(w2.b_status_undo)) if b.text().startswith(("Enregistrer dans le modèle", "✓"))).objectName() == "accent"
# quitter : retour à une carte ordinaire, bandeau caché ; ouvrir une autre carte quitte aussi l'éditeur
w2.action_editeur_quitter()
assert w2.editeur is None and w2.bandeau.isHidden() and w2.card["type"] == nid and w2.act_ed_toggle.isEnabled() and "Passer en mode" in w2.act_ed_toggle.text() and w2.b_obj_txt.isEnabled()
w2.action_editeur_demarrer(); assert w2.editeur
w2.action_new("equipement_base")
assert w2.editeur is None and w2.card["type"] == "equipement" and w2.bandeau.isHidden()
w2.dirty = False; w.dirty = False
print("OK éditeur")

# « Créer un type » en un clic : copie, fenêtre fermée, type ouvert directement dans l'éditeur
w.dirty = False
dlg2 = TypesPersoDialog(ws)
assert dlg2.chk_ouvrir.isChecked()                                                 # coché par défaut
QInputDialog.getText = staticmethod(lambda *a, **k: ("Un clic", True))
dlg2.src.setCurrentIndex(dlg2.src.findData("equipement"))
dlg2._copier()
assert dlg2.ouvrir and dlg2.cree and dlg2.result() == 1
w.ouvrir_type_en_edition(dlg2.cree)
assert w.editeur and w.card["type"] == dlg2.cree and not w.bandeau.isHidden()
print("OK ouverture directe")
