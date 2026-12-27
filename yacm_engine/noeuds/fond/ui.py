"""Widget « fond » : image de la bibliothèque ou couleur unie."""
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from yacm_app.dialogs import LibraryDialog
from yacm_engine.i18n import tr
from yacm_app.interface import FW
from yacm_app.widgets import _row


class Fond(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.widget = QWidget()
        v = QVBoxLayout(self.widget)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        self.lbl = QLabel("")
        self.lbl.setObjectName("muted")
        v.addWidget(self.lbl)
        b1 = QPushButton(tr("Choisir dans la bibliothèque…"))
        b1.clicked.connect(self._library)
        b1.setEnabled(bool(ctx.data.pack.bibliotheque("fonds")))           # le dossier de fonds est déclaré par le pack
        b1.setVisible(not ctx.params.get("couleur_seule"))                 # type où l'image est un élément à part : ici, la couleur seule
        b2 = QPushButton(tr("Couleur unie…"))
        b2.clicked.connect(self._color)
        v.addWidget(_row(b1, b2))

    def load(self, card):
        fond = self.get(card, {}) or {}
        if self.ctx.params.get("couleur_seule"):
            fond = {} if fond.get("type") == "image" else fond
        self.lbl.setText(tr("Image : {f}", f=fond.get("fichier", "—")) if fond.get("type") == "image"
                         else tr("Couleur unie : {c}", c=fond.get("couleur", "")))

    def _set(self, value):
        win = self.ctx.win
        self.put(win.card, value)
        win.commit()
        win.sync_ui()

    def _library(self):
        dlg = LibraryDialog(self.ctx.data, self.ctx.data.pack.bibliotheque("fonds"), tr("Choisir un fond"), self.ctx.win)
        if dlg.exec():
            if dlg.selected:
                self._set({"type": "image", "fichier": dlg.selected})

    def _color(self):
        cur = self.get(self.ctx.win.card, {}) or {}
        c = QColorDialog.getColor(QColor(cur.get("couleur", "#cbbf9f")), self.ctx.win, tr("Fond : couleur unie"))
        if c.isValid():
            self._set({"type": "couleur", "couleur": c.name()})


def creer(nom, ctx):
    return Fond(ctx)
