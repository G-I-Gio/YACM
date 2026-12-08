"""Barre verticale de l'éditeur de dégradé : le haut de la barre est le haut de la forme ou des lettres, des repères se posent et se déplacent à la souris."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from yacm_engine import degrade_edition

from ..widgets import GOLD


class StopBar(QWidget):
    """Barre verticale (haut des lettres → bas) avec des repères déplaçables."""

    changed = Signal()
    selectionChanged = Signal(int)
    released = Signal()                                      # fin d'un glissement ou d'un ajout : l'historique note l'état

    def __init__(self, stops, parent=None):
        super().__init__(parent)
        self.stops = stops
        self.sel = 0
        self.setFixedWidth(70)
        self.setMinimumHeight(230)
        self.setMouseTracking(True)
        self._drag = False

    def _bar(self):
        return QRectF(8, 12, 30, self.height() - 24)

    def _y(self, pos):
        b = self._bar()
        return b.top() + pos * b.height()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        b = self._bar()
        g = QLinearGradient(0, b.top(), 0, b.bottom())
        for st in sorted(self.stops, key=lambda s: s["pos"]):
            g.setColorAt(st["pos"], QColor(st["couleur"]))
        p.setPen(QPen(QColor("#5a544c"), 1))
        p.setBrush(g)
        p.drawRoundedRect(b, 5, 5)
        for i, st in enumerate(self.stops):
            y = self._y(st["pos"])
            tri = QPainterPath()
            tri.moveTo(b.right() + 4, y)
            tri.lineTo(b.right() + 18, y - 8)
            tri.lineTo(b.right() + 18, y + 8)
            tri.closeSubpath()
            p.setPen(QPen(QColor(GOLD) if i == self.sel else QColor("#8d8576"), 2 if i == self.sel else 1))
            p.setBrush(QColor(st["couleur"]))
            p.drawPath(tri)

    def _nearest(self, y):
        best, bd = None, 12
        for i, st in enumerate(self.stops):
            d = abs(self._y(st["pos"]) - y)
            if d < bd:
                best, bd = i, d
        return best

    def mousePressEvent(self, e):
        y = e.position().y()
        i = self._nearest(y)
        if i is None:
            b = self._bar()
            pos = min(1.0, max(0.0, (y - b.top()) / b.height()))
            self.stops.append({"pos": round(pos, 3), "couleur": self.color_at(pos)})
            i = len(self.stops) - 1
            self.changed.emit()
        self.sel = i
        self._drag = True
        self.selectionChanged.emit(i)
        self.update()

    def mouseMoveEvent(self, e):
        if self._drag:
            b = self._bar()
            self.stops[self.sel]["pos"] = round(min(1.0, max(0.0, (e.position().y() - b.top()) / b.height())), 3)
            self.changed.emit()
            self.update()

    def mouseReleaseEvent(self, _e):
        self._drag = False
        self.released.emit()

    def color_at(self, pos):
        return degrade_edition.couleur_a(self.stops, pos)
