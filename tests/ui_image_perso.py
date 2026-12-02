"""Image personnalisée (fenêtre) : case dans l'engrenage d'une liste d'images, champ « Choisir une image… » dans Contenu (affiché seulement pour le choix libre),
choix d'un fichier de la bibliothèque, écrit dans la carte."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QImage, QColor
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app.dialogs import ElementDialog
from yacm_app.ui import MainWindow, apply_theme
from yacm_app.workspace import Workspace
from yacm_engine import types_perso as tp, styles as sty

tmp = Path(tempfile.mkdtemp())
try:
    ws = Workspace(user=tmp)
    apply_theme(app, tmp / "cache")
    pk = ws.pack
    nid = tp.dupliquer(pk, "equipement", "Image perso", "image_perso")
    for nom, coul in (("a", "#ff0000"), ("b", "#00ff00")):
        im = QImage(40, 40, QImage.Format_ARGB32); im.fill(QColor(coul)); im.save(str(tmp / f"{nom}.png"))
    tp.ajouter_element(pk, nid, "image_au_choix", {"nom": "Emblème", "options": [{"fichier": str(tmp / "a.png"), "nom": "Rouge"}, {"fichier": str(tmp / "b.png"), "nom": "Vert"}]})

    # --- engrenage : la case n'est pas cochée ; la cocher écrit `image_libre`
    d = ElementDialog(tp.lire_element(pk, nid, "embleme"), None)
    assert d.texte_libre is not None and not d.texte_libre.case.isChecked()
    assert "Autre" in d.texte_libre.case.text() and "image" in d.texte_libre.case.text()
    d.texte_libre.case.setChecked(True)
    d.texte_libre.champ.setText("Mon image")
    d._ok()
    assert d.reglages.get("image_libre") == "Mon image" and "texte_libre" not in d.reglages, d.reglages
    tp.regler_element(pk, nid, "embleme", **d.reglages)
    d2 = ElementDialog(tp.lire_element(pk, nid, "embleme"), None)
    assert d2.texte_libre.case.isChecked() and d2.texte_libre.champ.text() == "Mon image"
    d2._ok()
    assert "image_libre" not in d2.reglages, "rien ne change : rien n'est renvoyé"

    # --- fenêtre : une carte du type
    w = MainWindow(ws)
    w.show()
    w.action_new(sorted(sty.variants_of(pk, nid))[0])
    app.processEvents()
    perso = next(f for f in w.panels.fws if f.ctx.id == "embleme" and f.ctx.spec.get("cle") == "perso")
    liste = next(f for f in w.panels.fws if f.ctx.id == "embleme" and f.ctx.spec.get("cle") == "choix")
    assert not perso.widget.isVisibleTo(w), "champ caché tant que le choix est une image de la liste"
    i = liste.combo.findData("perso")
    assert i >= 0, [liste.combo.itemData(k) for k in range(liste.combo.count())]
    liste.combo.setCurrentIndex(i)
    app.processEvents()
    assert perso.widget.isVisibleTo(w), "champ affiché pour le choix « image personnalisée »"
    import yacm_app.dialogs as dlgs

    class Faux:
        selected = "perso.png"

        def __init__(self, *a, **k): pass

        def exec(self): return True

    vrai = dlgs.LibraryDialog
    dlgs.LibraryDialog = Faux
    try:
        perso._choisir()
    finally:
        dlgs.LibraryDialog = vrai
    app.processEvents()
    assert perso.edit.text() == "perso.png" and w.card["valeurs"]["embleme.perso"] == "perso.png", w.card["valeurs"]
    liste.combo.setCurrentIndex(0)
    app.processEvents()
    assert not perso.widget.isVisibleTo(w)
    w.dirty = False
    print("OK ui_image_perso")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
