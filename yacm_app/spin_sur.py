"""Compteur entier qui accepte n'importe quelle valeur sans exception : une valeur hors bornes (JSON modifié à la main : 1e99) est ramenée aux bornes, un texte ou un
objet donne la borne basse. `QSpinBox.setValue` lève sinon `OverflowError` au-delà de 32 bits."""
from PySide6.QtWidgets import QSpinBox


class SpinSur(QSpinBox):
    def __init__(self, lo: int, hi: int):
        super().__init__()
        self.setRange(lo, hi)

    def setValue(self, v) -> None:                       # noqa: N802 (nom Qt)
        try:
            v = int(round(float(v)))
        except (TypeError, ValueError, OverflowError):
            v = self.minimum()
        super().setValue(max(self.minimum(), min(self.maximum(), v)))
