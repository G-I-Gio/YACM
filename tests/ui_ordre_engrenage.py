"""Fenêtre ⚙ : ce qui est propre à l'élément (liste de choix, table) vient juste après le nom, avant les réglages généraux ; les autres éléments gardent l'ordre habituel."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app.dialogs import ElementDialog
from yacm_engine import types_perso as tp
from yacm_engine.pack import Pack

u = Path(tempfile.mkdtemp())
try:
    pk = Pack(ROOT / "PACKS" / "warhammer_quest", user=u)
    nid = tp.dupliquer(pk, "equipement", "Ordre engrenage", "ordre_engrenage")
    liste = tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Rang", "options": "Un\nDeux", "autre": "Autre…"})
    fixe = tp.ajouter_element(pk, nid, "texte_fixe", {"nom": "Mention", "texte": "x"})

    def place(d, w):
        return d.layout().indexOf(w)

    d = ElementDialog(tp.lire_element(pk, nid, liste), None)
    assert place(d, d.nom) < place(d, d.editeur_choix) < place(d, d.texte_libre) < place(d, d.cases["contenu"]), "liste : nom, choix, « Autre… », puis réglages généraux"
    assert place(d, d.cases["contenu"]) < place(d, d.verrou) < place(d, d.etat)
    table = {"colonnes": ["A"], "lignes": [{"cle": "Un", "valeurs": ["1"]}, {"cle": "Deux", "valeurs": ["2"]}]}
    jet = tp.ajouter_element(pk, nid, "valeur_table", {"nom": "Jet", "element": liste, "table": table, "colonne": "A", "saisie": "libre"})
    t = ElementDialog(tp.lire_element(pk, nid, jet), None)
    assert place(t, t.nom) < place(t, t.selecteur) < place(t, t.cases["contenu"]), "table : sélecteur, table, colonne avant les réglages généraux"
    f = ElementDialog(tp.lire_element(pk, nid, fixe), None)
    assert f.editeur_choix is None and place(f, f.nom) < place(f, f.cases["contenu"]), "élément ordinaire : ordre habituel"
    print("OK ui_ordre_engrenage")
finally:
    shutil.rmtree(u, ignore_errors=True)
