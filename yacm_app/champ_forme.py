"""Champs de l'onglet Style propres aux formes : opacité en pourcentage, bordure (case + peinture + épaisseur)."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QLabel, QSpinBox

import copy

from .interface import FW, Contour, _defaut_pack, _put_ou_retirer
from .widgets import _row
from .widgets_peinture import PeintureButton


class Opacite(FW):
    """Opacité enregistrée entre 0 et 1, affichée de 0 à 100 %. Elle suit la valeur du type tant qu'on n'y touche pas (`herite`)."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.spin = QSpinBox()
        self.spin.setRange(0, 100)
        self.spin.setSuffix(" %")
        self.spin.setKeyboardTracking(False)
        self.spin.valueChanged.connect(lambda *_: ctx.edited(self, "opacite:" + ctx.id))
        self.widget = _row(QLabel(ctx.libelle()), None, self.spin)

    def load(self, card):
        d = _defaut_pack(self.ctx)
        self.spin.blockSignals(True)
        self.spin.setValue(round(float(self.get(card, 1.0 if d is None else d)) * 100))
        self.spin.blockSignals(False)

    def apply(self, card):
        d = _defaut_pack(self.ctx)
        _put_ou_retirer(self, card, round(self.spin.value() / 100, 2), round(float(d), 2) if d is not None else None)


class Bordure(Contour):
    """Bordure d'une forme : le contour des textes, avec une épaisseur de départ plus fine."""
    DEFAUT = {"ep": 4, "peinture": {"type": "couleur", "couleur": "#000000"}}


class Teinte(FW):
    """Teinte facultative d'une image : une case (décochée = image d'origine, sans teinte) et la couleur à lui donner. Valeur : None ou une peinture."""
    DEFAUT = {"type": "couleur", "couleur": "#c9a24b"}

    def __init__(self, ctx):
        super().__init__(ctx)
        self._v = None
        self.chk = QCheckBox(ctx.libelle())
        self.btn = PeintureButton(ctx.data)
        self.chk.toggled.connect(self._toggled)
        self.btn.changed.connect(self._couleur)
        self.widget = _row(self.chk, None, self.btn)

    def _toggled(self, on):
        self._v = copy.deepcopy(self.btn.value if on and self.btn.value else self.DEFAUT) if on else None
        self._show()
        self.ctx.edited(self, "teinte:" + self.ctx.id)

    def _couleur(self, v):
        if self._v is not None:
            self._v = v
            self.ctx.edited(self, "teinte:" + self.ctx.id)

    def _show(self):
        self.chk.blockSignals(True)
        self.chk.setChecked(self._v is not None)
        self.chk.blockSignals(False)
        self.btn.setEnabled(self._v is not None)
        self.btn.set_value(self._v or self.DEFAUT)

    def load(self, card):
        v = self.get(card)
        self._v = copy.deepcopy(v) if v else None
        self._show()

    def apply(self, card):
        self.put(card, copy.deepcopy(self._v))
