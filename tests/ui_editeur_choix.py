"""Un seul éditeur de liste : la fenêtre d'ajout et les réglages ⚙ montrent les mêmes lignes (nom affiché, texte ou image, ▲ ▼ ✕) et se lisent de la même façon."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QFileDialog
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QColor
from yacm_app.dialogs import BibliothequeDialog, ElementDialog
from yacm_app.editeur_choix import EditeurChoix
from yacm_engine import recettes as rc, types_perso as tp
from yacm_engine.pack import Pack

u = Path(tempfile.mkdtemp())
try:
    pk = Pack(ROOT / "PACKS" / "warhammer_quest", user=u)
    nid = tp.dupliquer(pk, "equipement", "Editeur choix", "editeur_choix")
    d = BibliothequeDialog(rc.charger(pk), None, None, object())            # `data` : seulement transmis à la bibliothèque d'images, remplacée plus bas

    def choisir(rid):
        for i in range(d.arbre.topLevelItemCount()):
            fam = d.arbre.topLevelItem(i)
            for j in range(fam.childCount()):
                if fam.child(j).data(0, 0x0100) == rid:
                    d.arbre.setCurrentItem(fam.child(j))
                    return
        raise AssertionError(rid)

    # --- liste de textes : nom affiché ≠ texte, ordre, retrait, à la création
    choisir("texte_predefini")
    ed = d._champs["options"][1]
    assert isinstance(ed, EditeurChoix) and ed.genre == "texte" and len(ed.rangees) == 2
    ed.rangees[0]["champ"].setText("Faible"); ed.rangees[0]["ct"].setText("Dégâts 1")
    ed.ajouter(); ed.rangees[2]["champ"].setText("Fort"); ed.rangees[2]["ct"].setText("Dégâts 3")
    ed.bouger(2, -1)
    assert [r["libelle"] for r in ed.rangees] == ["Faible", "Fort", "Deuxième choix"]
    ed.retirer(2)
    d._champs["nom"][1].setText("Puissance")
    d._valider()
    rep = d.reponses["options"]
    assert rep == [{"libelle": "Faible", "texte": "Dégâts 1"}, {"libelle": "Fort", "texte": "Dégâts 3"}], rep
    iid = tp.ajouter_element(pk, nid, d.recette, d.reponses)
    opts = tp.lire_element(pk, nid, iid)["choix"]["options"]
    assert [(o["libelle"], o["texte"]) for o in opts] == [("Faible", "Dégâts 1"), ("Fort", "Dégâts 3")], opts
    # le ⚙ montre les mêmes lignes
    g = ElementDialog(tp.lire_element(pk, nid, iid), None)
    assert [(r["libelle"], r["texte"]) for r in g.editeur_choix.rangees] == [("Faible", "Dégâts 1"), ("Fort", "Dégâts 3")]
    assert not g.editeur_choix.modifiee()
    g.editeur_choix.rangees[1]["champ"].setText("Très fort")
    assert g.editeur_choix.modifiee()
    # un nom vide est refusé dans le ⚙, ignoré à la création
    g.editeur_choix.rangees[0]["champ"].setText("  ")
    assert not g.editeur_choix.noms_valides()

    # --- liste d'images : ajout multiple, ordre, aperçu
    png = []
    for n, coul in (("a", "#ff0000"), ("b", "#00ff00")):
        im = QImage(30, 30, QImage.Format_ARGB32); im.fill(QColor(coul)); f = u / f"{n}.png"; im.save(str(f)); png.append(str(f))
    import yacm_app.dialogs.bibliotheque_styles as bs
    appels = []
    bs.choisir_images = lambda data, parent, titre="", multiple=False: (appels.append(multiple), png)[1]       # la bibliothèque d'images, pas le sélecteur de fichiers
    QFileDialog.getOpenFileNames = staticmethod(lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("sélecteur de fichiers : la bibliothèque d'images est le seul chemin")))
    choisir("image_au_choix")
    ei = d._champs["options"][1]
    assert ei.genre == "image" and ei.rangees == []
    ei.ajouter()
    assert appels == [True], "plusieurs images à la fois, depuis la bibliothèque"
    assert [r["libelle"] for r in ei.rangees] == ["a", "b"]
    assert not ei._grille.itemAtPosition(0, 0).widget().pixmap().isNull(), "aperçu en face du nom"
    ei.bouger(0, 1)
    ei.retirer(1)
    assert [r["libelle"] for r in ei.rangees] == ["b"], "on peut tout retirer à la création (minimum 0)"
    ei.ajouter()
    ei.rangees[0]["champ"].setText("Vert")
    d._champs["nom"][1].setText("Emblème")
    d._valider()
    assert d.reponses["options"] == [{"fichier": png[1], "nom": "Vert"}, {"fichier": png[0], "nom": "a"}, {"fichier": png[1], "nom": "b"}], d.reponses["options"]
    iid2 = tp.ajouter_element(pk, nid, d.recette, d.reponses)
    g2 = ElementDialog(tp.lire_element(pk, nid, iid2), None)
    assert g2.editeur_choix.genre == "image" and len(g2.editeur_choix.rangees) == 3
    assert g2.editeur_choix.minimum == 1
    print("OK ui_editeur_choix")
finally:
    shutil.rmtree(u, ignore_errors=True)
