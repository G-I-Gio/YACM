"""Petits aperçus partagés par les boîtes de dialogue (échantillon, grille de planche, damier de transparence)."""
from __future__ import annotations


from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from yacm_engine.draw import make_font, paint_of

from ..widgets import EDITOR_FONT, GOLD


class SamplePreview(QWidget):
    """Texte d'exemple peint avec le dégradé (vertical, comme sur la carte)."""

    def __init__(self, get_value, parent=None):
        super().__init__(parent)
        self.get_value = get_value
        self.setMinimumSize(300, 150)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.fillRect(self.rect(), QColor("#000000"))
        f = make_font(EDITOR_FONT[0], 74)
        path = QPainterPath()
        path.addText(0, 0, f, "ABC")
        r = path.boundingRect()
        cap = 74 * 0.66
        base = self.height() / 2 + cap / 2
        path.translate(self.width() / 2 - r.center().x(), base)
        p.setPen(Qt.NoPen)
        p.setBrush(paint_of(self.get_value(), base - cap, base))
        p.drawPath(path)


# --- bibliothèque d'images
def _checker(size=256, sq=12) -> QPixmap:
    pm = QPixmap(size, size)
    p = QPainter(pm)
    for y in range(0, size, sq):
        for x in range(0, size, sq):
            p.fillRect(x, y, sq, sq, QColor("#3b3835") if ((x // sq + y // sq) % 2) else QColor("#2d2a28"))
    p.end()
    return pm


# --- export du deck
class GridPreview(QWidget):
    """Schéma de la planche : emplacements remplis (cartes) et vides."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows, self.cols, self.used, self.over = 7, 10, 0, 0
        self.ratio = (2, 3)               # remplacé par le format du pack dès l'ouverture de la fenêtre d'export
        self.setMinimumHeight(150)

    def set_state(self, rows, cols, used, over):
        self.rows, self.cols, self.used, self.over = rows, cols, used, over
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = max(1, self.rows * self.cols)
        gap = 3
        cw = (self.width() - 2) / self.cols
        ch = (self.height() - 2) / self.rows
        rw, rh = self.ratio
        w = min(cw - gap, (ch - gap) * rw / rh)
        h = w * rh / rw
        ox = (self.width() - self.cols * (w + gap) + gap) / 2
        oy = (self.height() - self.rows * (h + gap) + gap) / 2
        for i in range(n):
            x, y = ox + (i % self.cols) * (w + gap), oy + (i // self.cols) * (h + gap)
            p.setPen(QPen(QColor("#4a453f"), 1))
            p.setBrush(QColor(GOLD) if i < self.used else QColor("#1b1918"))
            p.drawRoundedRect(QRectF(x, y, w, h), 2, 2)
