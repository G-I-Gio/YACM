"""Le champ « texte libre » d'une liste de textes n'est affiché que si le choix « texte libre » est sélectionné."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app.ui import MainWindow, apply_theme
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
try:
    ws = Workspace(user=tmp)
    apply_theme(app, tmp / "cache")
    w = MainWindow(ws)
    w.show()
    nid = ws.dupliquer_type("tresor", "Mon trésor")
    iid = ws.ajouter_element(nid, "texte_predefini", {"nom": "Rareté", "options": "Commun\nRare"})
    w.action_new(ws.variants_of(nid)[0])
    app.processEvents()

    def champs():
        libre = next(f for f in w.panels.fws if f.ctx.id == iid + "_sel" and f.ctx.spec.get("cle") == "libre")
        liste = next(f for f in w.panels.fws if f.ctx.id == iid + "_sel" and f.ctx.spec.get("cle") == "choix")
        return libre, liste
    libre, liste = champs()
    assert not libre.widget.isVisibleTo(w) and not libre.own_label.isVisibleTo(w), "sans choix « texte libre », le champ est masqué"
    ws.regler_element(nid, iid, texte_libre="Autre…")
    w.action_new(ws.variants_of(nid)[0])
    app.processEvents()
    libre, liste = champs()
    assert not libre.widget.isVisibleTo(w), "le choix « texte libre » existe mais n'est pas sélectionné : masqué"
    liste.combo.setCurrentIndex(liste.combo.findText("Autre…"))
    app.processEvents()
    assert libre.widget.isVisibleTo(w) and libre.own_label.isVisibleTo(w), "choix « Autre… » sélectionné : le champ apparaît"
    libre.widget.setText("Légendaire")
    liste.combo.setCurrentIndex(0)
    app.processEvents()
    assert not libre.widget.isVisibleTo(w), "un autre choix : le champ se masque de nouveau"
    print("OK ui_texte_libre")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
