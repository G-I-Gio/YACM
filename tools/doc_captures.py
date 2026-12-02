"""Captures d'écran de la documentation (fenêtre hors écran) : `python tools/doc_captures.py [dossier]` (défaut : docs/images).

Les captures sont regénérées à chaque version : aucune n'est faite à la main. Elles montrent l'application avec un espace utilisateur neuf."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))


def _menu_du_bouton(w, texte):
    from PySide6.QtWidgets import QToolButton
    for b in w.findChildren(QToolButton):
        if b.text().strip().endswith(texte) and b.menu():
            return b.menu()
    return None


def _photo_menu(menu, chemin):
    menu.adjustSize()
    menu.grab().save(str(chemin))


def capturer(sortie: Path) -> list[str]:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from yacm_app.ui import MainWindow, apply_theme
    from yacm_app.workspace import Workspace
    tmp = Path(tempfile.mkdtemp())
    ws = Workspace(user=tmp)
    apply_theme(app, tmp / "cache")
    w = MainWindow(ws)
    w.resize(1280, 800)
    w.show()
    app.processEvents()
    w.action_new(next(iter(ws.styles)))
    app.processEvents()
    w._do_render()
    app.processEvents()
    sortie.mkdir(parents=True, exist_ok=True)
    faits = []

    def photo(nom, cible):
        app.processEvents()
        cible.grab().save(str(sortie / nom))
        faits.append(nom)

    photo("fenetre.png", w)
    for i, nom in enumerate(("onglet_contenu.png", "onglet_style.png", "onglet_calques.png", "onglet_historique.png")):
        w.tabs.setCurrentIndex(i)
        photo(nom, w.tabs)
    w.tabs.setCurrentIndex(0)
    for texte, nom in (("Fichier", "menu_fichier.png"), ("Exporter", "menu_exporter.png"), ("Langue", "menu_langue.png")):
        m = _menu_du_bouton(w, texte)
        if m is not None:
            _photo_menu(m, sortie / nom)
            faits.append(nom)
    return faits


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "docs" / "images"
    print("\n".join(capturer(dest)))
