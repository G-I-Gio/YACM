"""Fenêtres du lot 2 : éditeur de table en grille (saisie, collage depuis un tableur, reprise d'une table du pack, validation), bibliothèque avec sélecteur / table /
colonne / saisie, images au choix nommées, engrenage d'un élément qui lit une table."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
app = QApplication.instance() or QApplication([])
from yacm_app.dialogs import BibliothequeDialog, ElementDialog, TableDialog
from yacm_app.workspace import Workspace
from yacm_engine import types_perso as tp

QMessageBox.warning = staticmethod(lambda *a, **k: warns.append(a[2]))
warns: list = []
u = Path(tempfile.mkdtemp())
try:
    ws = Workspace()
    ws.set_pack(ROOT / "PACKS" / "warhammer_quest") if hasattr(ws, "set_pack") else None
    pk = ws.pack
    pk.user = u
    pk.reload()
    nid = tp.dupliquer(pk, "equipement", "Test", "test")

    # --- grille
    d = TableDialog(None, ws.tables_du_pack())
    assert d.grille.rowCount() == 1 and d.grille.columnCount() == 2
    QApplication.clipboard().setText("Combat\ta\tb\n1\t4\t5\n2\t3\t4\n")
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
    d._coller()
    assert d._lire() == {"colonnes": ["a", "b"], "lignes": [{"cle": "1", "valeurs": ["4", "5"]}, {"cle": "2", "valeurs": ["3", "4"]}]}, d._lire()
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
    QApplication.clipboard().setText("7\tx\ty\tz\n8\tu\tv\tw")
    d._coller()
    assert d._lire()["colonnes"] == ["1", "2", "3"] and d._lire()["lignes"][0]["cle"] == "7"
    d._ajouter_ligne(); d._ok()                                     # une ligne sans clé : message, pas d'acceptation
    assert d.table is None and warns and "clé" in warns[-1]
    d.grille.setCurrentCell(2, 0); d._retirer_ligne()
    d._ok()
    assert d.table and [l["cle"] for l in d.table["lignes"]] == ["7", "8"]
    pack_tables = ws.tables_du_pack()
    assert pack_tables and pack_tables[0][1]["colonnes"][:2] == ["1", "2"]
    d2 = TableDialog(None, pack_tables)
    d2.pack_combo.setCurrentIndex(1)
    assert d2._lire()["lignes"] and len(d2._lire()["colonnes"]) == 10
    d2._ok()
    assert d2.table and len(d2.table["colonnes"]) == 10
    table = d2.table

    # --- bibliothèque : « Ligne de valeurs d'après une table »
    tp.ajouter_element(pk, nid, "champ_sans_affichage", {"nom": "Combat"})
    ctx = ws.contexte_bibliotheque(nid)
    assert ("combat", "Combat  (combat)") in ctx["selecteurs"] and ctx["tables"]
    bib = BibliothequeDialog(ws.recettes(), None, ctx)
    racine = bib.arbre.invisibleRootItem()
    trouve = None
    for i in range(racine.childCount()):
        for j in range(racine.child(i).childCount()):
            if racine.child(i).child(j).data(0, Qt.UserRole) == "ligne_table":
                trouve = racine.child(i).child(j)
    bib.arbre.setCurrentItem(trouve)
    assert set(bib._champs) == {"nom", "element", "table", "saisie"}
    bib._champs["nom"][1].setText("Jets")
    bib._tables["table"] = table
    bib._champs["element"][1].setCurrentIndex(bib._champs["element"][1].findData("combat"))
    bib._champs["saisie"][1].setCurrentIndex(bib._champs["saisie"][1].findData("liste"))
    bib._valider()
    assert bib.recette == "ligne_table" and bib.reponses["element"] == "combat" and bib.reponses["saisie"] == "liste" and bib.reponses["table"] == table
    tp.ajouter_element(pk, nid, bib.recette, bib.reponses)
    assert "jets" in pk.types[nid]["graphe"]

    # --- valeur d'une colonne : la liste des colonnes suit la table
    bib2 = BibliothequeDialog(ws.recettes(), None, ctx)
    for i in range(racine.childCount()):
        pass
    for rid in ("valeur_table",):
        for i in range(bib2.arbre.invisibleRootItem().childCount()):
            for j in range(bib2.arbre.invisibleRootItem().child(i).childCount()):
                it = bib2.arbre.invisibleRootItem().child(i).child(j)
                if it.data(0, Qt.UserRole) == rid:
                    bib2.arbre.setCurrentItem(it)
    import yacm_app.dialogs as dm
    dm.TableDialog.exec = lambda self: (setattr(self, "table", table), QDialog.Accepted)[1]
    bib2._editer_table("table", bib2._champs["table"][1])
    assert bib2._champs["colonne"][1].count() == 10

    # --- images au choix nommées
    png1 = u / "PNG1.png"; QImage(20, 20, QImage.Format_ARGB32).save(str(png1))
    bib3 = BibliothequeDialog(ws.recettes(), None, ctx, ws)
    bib3.arbre.setCurrentItem(next(bib3.arbre.invisibleRootItem().child(i).child(j) for i in range(bib3.arbre.invisibleRootItem().childCount())
                                   for j in range(bib3.arbre.invisibleRootItem().child(i).childCount())
                                   if bib3.arbre.invisibleRootItem().child(i).child(j).data(0, Qt.UserRole) == "image_au_choix"))
    import yacm_app.dialogs.bibliotheque_styles as bs
    bs.choisir_images = lambda data, parent, titre="", multiple=False: [str(png1)]                    # la bibliothèque d'images (chemins complets)
    liste = bib3._champs["options"][1]
    liste.ajouter()
    assert liste.rangees[0]["champ"].text() == "PNG1"
    assert not liste._grille.itemAtPosition(0, 0).widget().pixmap().isNull(), "aperçu de l'image en face de son nom dès la bibliothèque"
    liste.rangees[0]["champ"].setText("Épée")
    bib3._champs["nom"][1].setText("Arme")
    bib3._valider()
    assert bib3.reponses["options"] == [{"fichier": str(png1), "nom": "Épée"}]
    tp.ajouter_element(pk, nid, "image_au_choix", bib3.reponses)
    assert tp.lire_element(pk, nid, "arme")["choix"]["options"][0]["libelle"] == "Épée"

    # --- engrenage d'un élément qui lit une table : table, colonne, saisie, choix ; seuls les changements sont rendus
    tp.ajouter_element(pk, nid, "valeur_table", {"nom": "Jet", "element": "combat", "table": table, "colonne": "3", "saisie": "libre"})
    ed = ElementDialog(tp.lire_element(pk, nid, "jet"), None, ws.tables_du_pack())
    assert ed.colonne is not None and ed.saisie is not None and ed.l_table is not None
    ed.colonne.setCurrentText("4"); ed.saisie.setCurrentIndex(ed.saisie.findData("numerique")); ed._ok()
    assert ed.reglages["colonne"] == "4" and ed.reglages["saisie"] == "numerique" and "table" not in ed.reglages, ed.reglages
    tp.regler_element(pk, nid, "jet", **{k: v for k, v in ed.reglages.items() if k in ("colonne", "saisie")})
    edv = ElementDialog(tp.lire_element(pk, nid, "jet"), None, ws.tables_du_pack())
    edv.accept = lambda: edv.setResult(1)            # pas de boucle modale
    edv._vers_style()
    assert edv.vers_style and edv.reglages["nom"], "le bouton Mise en forme valide et demande l'onglet Style"
    # liste de choix modifiable dans l'engrenage : ajout, ordre, retrait ; état par défaut
    tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Palier", "options": "Bas\nHaut"})
    edc = ElementDialog(tp.lire_element(pk, nid, "palier"), None)
    edc.editeur_choix.ajouter()
    edc.editeur_choix.rangees[2]["champ"].setText("Milieu"); edc.editeur_choix.rangees[2]["ct"].setText("MID")
    edc.editeur_choix.bouger(2, -1)
    edc.editeur_choix.retirer(2)
    assert edc.etat.findData("option") < 0, "sans case à cocher, pas d'optionnel"
    edc.etat.setCurrentIndex(edc.etat.findData("non"))
    edc._ok()
    cl = edc.reglages["choix_liste"]
    assert [x["libelle"] for x in cl] == ["Bas", "Milieu"] and cl[0]["valeur"] == "Bas" and cl[1]["valeur"] is None and cl[1]["texte"] == "MID", cl
    assert edc.reglages["etat"] == "non"
    tp.regler_element(pk, nid, "palier", **edc.reglages)
    assert [o["libelle"] for o in tp.lire_element(pk, nid, "palier")["choix"]["options"]] == ["Bas", "Milieu"]
    inf = dict(tp.lire_element(pk, nid, "jet"))                      # ordre des champs : fenêtre alimentée par deux champs de Contenu
    inf["libelles"] = [{"cle": "a", "onglet": "contenu", "genre": "saisie", "defaut": "A", "actuel": "Champ A"}, {"cle": "b", "onglet": "contenu", "genre": "saisie", "defaut": "B", "actuel": "Champ B"}]
    inf["ordre_champs"] = ["a", "b"]
    edo = ElementDialog(inf, None)
    assert edo.liste_champs is not None and edo.liste_champs.count() == 2
    edo._ok(); assert "ordre_champs" not in edo.reglages
    edo.liste_champs.setCurrentRow(0); edo._bouger_champ(1); edo._ok()
    assert edo.reglages["ordre_champs"] == ["b", "a"], edo.reglages
    ed0 = ElementDialog(tp.lire_element(pk, nid, "jet"), None); ed0._ok()
    assert "colonne" not in ed0.reglages and "saisie" not in ed0.reglages and "choix" not in ed0.reglages
    tp.ajouter_element(pk, nid, "champ_sans_affichage", {"nom": "Autre"})
    ed2 = ElementDialog(tp.lire_element(pk, nid, "jet"), None, ws.tables_du_pack())
    assert ed2.selecteur.currentData() == "combat" and ed2.selecteur.findData("autre") >= 0 and ed2.selecteur.findData("jet") < 0
    ed2.selecteur.setCurrentIndex(ed2.selecteur.findData("autre")); ed2._ok()
    assert ed2.reglages["selecteur"] == "autre"
    tp.regler_element(pk, nid, "jet", selecteur="autre")
    assert tp.lire_element(pk, nid, "jet")["table"]["selecteur_id"] == "autre"
    eda = ElementDialog(tp.lire_element(pk, nid, "arme"), None)
    assert len(eda.editeur_choix.rangees) == 1
    from PySide6.QtWidgets import QLabel
    assert any(l.pixmap() is not None and not l.pixmap().isNull() for l in eda.findChildren(QLabel)), "aperçu de l'image en face de son nom"
    eda.editeur_choix.rangees[0]["champ"].setText("Lame"); eda._ok()
    assert [(x["valeur"], x["libelle"]) for x in eda.reglages["choix_liste"]] == [("Épée", "Lame")] or eda.reglages["choix_liste"][0]["libelle"] == "Lame", eda.reglages
    # texte libre : case à cocher + nom dans la fenêtre de l'engrenage (liste de textes seulement)
    assert edc.texte_libre is not None and not edc.texte_libre.case.isChecked() and eda.texte_libre is not None and not eda.texte_libre.case.isChecked() and "image" in eda.texte_libre.case.text() and "Autre" in eda.texte_libre.case.text()
    edl = ElementDialog(tp.lire_element(pk, nid, "palier"), None); edl._ok()
    assert "texte_libre" not in edl.reglages
    edl.texte_libre.case.setChecked(True); edl.texte_libre.champ.setText("Autre valeur"); edl._ok()
    assert edl.reglages["texte_libre"] == "Autre valeur"
    tp.regler_element(pk, nid, "palier", **edl.reglages)
    edl2 = ElementDialog(tp.lire_element(pk, nid, "palier"), None)
    assert edl2.texte_libre.case.isChecked() and edl2.texte_libre.champ.text() == "Autre valeur"
    edl2.texte_libre.case.setChecked(False); edl2._ok()
    assert edl2.reglages["texte_libre"] == ""
    print("OK ui_tables")
finally:
    shutil.rmtree(u, ignore_errors=True)
