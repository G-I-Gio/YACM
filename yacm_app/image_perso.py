"""Champ « image personnalisée » d'une liste d'images (onglet Contenu)."""
from __future__ import annotations

from PySide6.QtWidgets import QLineEdit, QPushButton

from yacm_engine.i18n import tr
from .widgets import _row
from .interface import Ligne


class ImagePerso(Ligne):
    """Image personnalisée d'une liste d'images : nom du fichier (lecture seule) et bouton « Choisir une image… » (bibliothèque d'images).
    Comme le texte libre, il n'est affiché que si le choix de la liste est le choix « libre » (`visible_si_libre`)."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.edit = QLineEdit()
        self.edit.setReadOnly(True)
        self.edit.setPlaceholderText(tr("(aucune image)"))
        btn = QPushButton(tr("Choisir une image…"))
        btn.clicked.connect(self._choisir)
        self.widget = _row(self.edit, None, btn)

    def _choisir(self):
        from .dialogs import LibraryDialog
        dlg = LibraryDialog(self.ctx.data, self.ctx.data.dossier_images(), tr("Bibliothèque d'images"), self.widget.window())
        if dlg.exec() and dlg.selected:
            self.edit.setText(dlg.selected)
            self.ctx.edited(self, "txt")

    def load(self, card):
        self.edit.setText(str(self.get(card, "")))

    def apply(self, card):
        self.put(card, self.edit.text())
