"""Un même geste pour une même tâche : choisir des images (bibliothèque, sélection multiple, chemins complets), choisir une couleur (menu des couleurs du pack,
favoris et récentes ; transparence seulement quand elle compte), confirmer une suppression (« Annuler » par défaut)."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QColorDialog, QDialog, QMessageBox
app = QApplication.instance() or QApplication([])
from yacm_app import ui
from yacm_app.confirmations import confirmer
from yacm_app.dialogs import LibraryDialog, choisir_images
from yacm_app.dialogs import bibliotheque_styles as bs
from yacm_app.dialogs.collection_dialog import EntreeDialog
from yacm_app.dialogs.table_dialog import BibliothequeDialog
from yacm_app.editeur_choix import EditeurChoix
from yacm_app import widgets_peinture as wp
from yacm_app.workspace import Workspace
from yacm_engine import recettes as rc

tmp = Path(tempfile.mkdtemp())
try:
    ws = Workspace(user=tmp)
    ui.apply_theme(app, tmp / "cache")
    rels = []
    for nom, coul in (("rouge", "#ff0000"), ("vert", "#00ff00"), ("bleu", "#0000ff")):
        im = QImage(30, 30, QImage.Format_ARGB32); im.fill(QColor(coul)); f = tmp / f"{nom}.png"; im.save(str(f)); rels.append(ws.import_image(f))

    # 1. bibliothèque : une image (comme avant) ou plusieurs ; `choisir_images` rend les chemins complets des fichiers
    d1 = LibraryDialog(ws, ws.dossier_images(), "t", None)
    d1._select(rels[0]); d1._ok()
    assert d1.selected == rels[0] and d1.selected_all == [rels[0]] and d1.result() == QDialog.Accepted
    d2 = LibraryDialog(ws, ws.dossier_images(), "t", None, multiple=True)
    assert d2.grid.selectionMode() == d2.grid.SelectionMode.ExtendedSelection and "images" in d2.bb.button(d2.bb.StandardButton.Ok).text()
    for i in range(d2.grid.count()):
        if d2.grid.item(i).data(0x0100) in rels[:2]:
            d2.grid.item(i).setSelected(True)
    d2._ok()
    assert sorted(d2.selected_all) == sorted(rels[:2]) and d2.selected in rels[:2] and d2.result() == QDialog.Accepted
    LibraryDialog.exec = lambda self: ([self.grid.item(i).setSelected(True) for i in range(self.grid.count()) if self.grid.item(i).data(0x0100) in rels], self._ok(), QDialog.Accepted)[2]
    chemins = choisir_images(ws, None, "t", multiple=True)
    assert len(chemins) == 3 and all(Path(c).is_file() and Path(c).is_absolute() for c in chemins), chemins
    LibraryDialog.exec = lambda self: QDialog.Rejected
    assert choisir_images(ws, None, "t") == [], "annuler : rien"

    # 2. les quatre écrans qui demandaient un fichier passent par la bibliothèque
    appels = []
    bs.choisir_images = lambda data, parent, titre="", multiple=False: (appels.append((data, multiple)), [chemins[0]] if not multiple else chemins[:2])[1]
    ed = EditeurChoix("image", [], minimum=0, data=ws)
    ed.ajouter()
    assert appels == [(ws, True)] and [r["libelle"] for r in ed.rangees] == [Path(c).stem for c in chemins[:2]]
    assert [r["fichier"] for r in ed.rangees] == chemins[:2], "les chemins complets restent la valeur échangée avec le type"
    try:
        EditeurChoix("image", []).ajouter()
        raise AssertionError("sans espace de travail, pas de bibliothèque : l'erreur doit se voir")
    except ValueError:
        pass
    bib = BibliothequeDialog(rc.charger(ws.pack), None, None, ws)
    champ = type("C", (), {"t": "", "setText": lambda self, x: setattr(self, "t", x)})()
    bib._parcourir(champ)
    assert champ.t == chemins[0] and appels[-1] == (ws, False)
    liste = type("L", (), {"added": [], "addItem": lambda self, it: self.added.append(it)})()
    bib._ajouter_images(liste)
    assert appels[-1] == (ws, True) and len(liste.added) == 2
    entree = EntreeDialog(None, ws.pack, None, ws)
    entree._choisir()
    assert entree.image == chemins[0] and appels[-1] == (ws, False)

    # 3. couleur : le menu des couleurs, la transparence seulement si demandée, les récentes sans transparence
    b = wp.PeintureButton(ws, couleur_seule=True)
    b.alpha = True
    QColorDialog.getColor = staticmethod(lambda *a, **k: QColor(10, 20, 30, 128))
    b._couleur_unie()
    assert b.value["couleur"] == "#800a141e" and "#0a141e" in ws.couleurs("recentes") and "#800a141e" not in ws.couleurs("recentes")
    b.alpha = False
    b._couleur_unie()
    assert b.value["couleur"] == "#0a141e", "sans demande de transparence, la couleur reste opaque"
    wp.PeintureButton._menu = lambda self, ancre=None: self._emit_couleur("#336699")                   # le choix d'une couleur du menu
    assert wp.choisir_couleur(ws, None, "#000000", "t") == "#336699"
    wp.PeintureButton._menu = lambda self, ancre=None: None                                              # menu fermé sans choix
    assert wp.choisir_couleur(ws, None, "#000000", "t") is None

    # 5. le menu et ses fenêtres ne sont pas filles du bouton teinté (sinon ils héritent de sa couleur de fond) ; la feuille de style est ciblée
    from PySide6.QtWidgets import QPushButton, QWidget
    fenetre = QWidget(); ancre = QPushButton("x", fenetre); ancre.setStyleSheet("QPushButton{background:#00ffff;}")
    vus_parents = []
    wp.PeintureButton._menu = lambda self, ancre=None: vus_parents.append(self.parent())
    wp.choisir_couleur(ws, ancre, "#000000", "t")
    assert vus_parents == [fenetre] and ancre not in [vus_parents[0]], "le sélecteur est fille de la fenêtre, pas du bouton"
    import re
    for f in ("marge_carte.py", "dialog_impression.py", "dialogs/export.py"):
        src = (ROOT / "yacm_app" / f).read_text(encoding="utf-8")
        assert not re.search(r'setStyleSheet\(f"background', src), f"{f} : feuille de style non ciblée (elle gagnerait les fenêtres filles)"

    # 6. « Dégradés et couleurs… » d'une couleur seule : la bibliothèque s'ouvre sur les couleurs et en choisit une (bouton ou double-clic)
    from yacm_app import dialogs
    ws.couleurs_nommees["test_rouille"] = {"nom": "Rouille", "couleur": "#b7410e", "_origine": "USERDATA"}
    dlg = dialogs.PalettesDialog(ws, mode="couleur")
    assert dlg.onglets.currentIndex() == 1 and not dlg.b_utiliser.isEnabled() and dlg.b_utiliser.text() == "Utiliser cette couleur"
    lst = dlg.couleurs.liste
    ligne = next(i for i in range(lst.count()) if lst.item(i).data(0x100) is not None)
    lst.setCurrentRow(ligne)
    assert dlg.b_utiliser.isEnabled()
    dlg.b_utiliser.click()
    cid = dlg.choix()
    assert cid in dict(ws.entrees_palette("couleurs")) and dlg.result() == QDialog.Accepted
    dlg.onglets.setCurrentIndex(0)
    assert not dlg.b_utiliser.isEnabled(), "sur l'onglet des dégradés, rien à utiliser en mode couleur"

    class Faux:
        def __init__(self, *x, **k): pass
        def exec(self): return 1
        def choix(self): return cid
    orig = dialogs.PalettesDialog
    dialogs.PalettesDialog = Faux
    bouton = wp.PeintureButton(ws, couleur_seule=True)
    recus = []
    bouton.changed.connect(recus.append)
    bouton._bibliotheque()
    dialogs.PalettesDialog = orig
    assert recus and recus[-1]["couleur"] == dict(ws.entrees_palette("couleurs"))[cid]["couleur"]

    # 4. confirmation : « Annuler » par défaut, vrai seulement sur « Oui »
    vus = []
    QMessageBox.question = staticmethod(lambda parent, titre, texte, boutons=None, defaut=None: (vus.append((boutons, defaut)), QMessageBox.Yes)[1])
    assert confirmer(None, "t", "x") is True and vus == [(QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)]
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Cancel)
    assert confirmer(None, "t", "x") is False
    print("OK ui_selecteurs_coherents")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
