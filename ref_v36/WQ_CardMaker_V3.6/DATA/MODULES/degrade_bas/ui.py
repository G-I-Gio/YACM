"""Dégradé d'arrière-plan inférieur : case (selon l'état de l'élément) + choix de la peinture."""
from PySide6.QtWidgets import QCheckBox

from wqcards.i18n import tr
from wqcards.interface import FW
from wqcards.widgets import PeintureButton, _row


class Degrade(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self._v = None
        self.chk = QCheckBox(tr("Dégradé d'arrière-plan inférieur"))
        self.btn = PeintureButton(ctx.data)
        self.chk.toggled.connect(self._toggled)
        self.btn.changed.connect(self._paint)
        self.widget = _row(self.chk, None, self.btn)

    def _toggled(self, on):
        self.btn.setEnabled(on)
        self.ctx.edited(self, None)

    def _paint(self, v):
        self._v = v
        self.ctx.edited(self, "degrade")

    def load(self, card):
        db = self.get(card, {}) or {}
        self.chk.setChecked(bool(db.get("actif")))
        self._v = db.get("peinture")
        self.btn.set_value(self._v)
        self.btn.setEnabled(self.chk.isChecked())

    def apply(self, card):
        db = dict(self.get(card, {}) or {})
        db["actif"] = self.chk.isChecked()
        db["peinture"] = self._v
        self.put(card, db)

    def set_states(self, el):
        st = el.get(self.element, "oui")
        self.visible = st != "non"
        self.widget.setVisible(self.visible)
        self.chk.setVisible(st == "option")
        if st == "oui":
            self.chk.setChecked(True)
            self.btn.setEnabled(True)


def creer(nom, ctx):
    return Degrade(ctx)
