"""Galerie en icônes dont le glisser-déposer réordonne les éléments, avec défilement régulier au bord."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QAbstractItemView, QListWidget

from .widgets import GOLD


class ReorderList(QListWidget):
    """Galerie en icônes dont le glisser-déposer RÉORDONNE les éléments (trait doré = point d'insertion)."""

    reordered = Signal(int, int)        # ancien rang, nouveau rang

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListWidget.IconMode)
        self.setMovement(QListWidget.Static)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.setDropIndicatorShown(False)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)      # défilement fluide ; un cran de molette = 3 × 20 px
        self.verticalScrollBar().setSingleStep(20)
        self.setAutoScroll(False)                      # le défilement pendant un glissement est le nôtre (régulier), pas celui de Qt (qui ralentit)
        self._src = None
        self._ind: QRect | None = None
        self._pos_glisse: QPoint | None = None         # dernière position du curseur pendant un glissement
        self._minuterie_defile = QTimer(self, interval=16)
        self._minuterie_defile.timeout.connect(self._defiler_en_glissant)

    MARGE_DEFILE = 70        # px : zone au bord de la liste où le glissement la fait défiler
    VITESSE_DEFILE = (3, 26)  # px par pas de 16 ms : au début de la zone, tout au bord

    def startDrag(self, actions):
        self._src = self.currentRow()
        super().startDrag(Qt.MoveAction)
        self._src = None
        self._ind = None
        self._arreter_defilement()
        self.viewport().update()

    def _vitesse_defilement(self, y: int) -> int:
        """Pas de défilement (px, négatif = vers le haut) pour un curseur à la hauteur `y` de la liste ; 0 hors des zones de bord."""
        h, m = self.viewport().height(), self.MARGE_DEFILE
        lent, vite = self.VITESSE_DEFILE
        if y < m:
            return -round(lent + (vite - lent) * min(1.0, (m - y) / m))
        if y > h - m:
            return round(lent + (vite - lent) * min(1.0, (y - (h - m)) / m))
        return 0

    def _defiler_en_glissant(self):
        if self._pos_glisse is None:
            self._arreter_defilement()
            return
        pas = self._vitesse_defilement(self._pos_glisse.y())
        if pas == 0:
            self._minuterie_defile.stop()
            return
        sb = self.verticalScrollBar()
        sb.setValue(sb.value() + pas)
        self._ind = self._target(self._pos_glisse)[1]          # le repère suit la liste qui défile sous le curseur
        self.viewport().update()

    def _arreter_defilement(self):
        self._minuterie_defile.stop()
        self._pos_glisse = None

    def _target(self, pos):
        """(rang d'insertion 0..n, rectangle du repère) selon la position du curseur."""
        n = self.count()
        vis = [i for i in range(n) if not self.item(i).isHidden()]
        if not vis:
            return 0, None
        best, bd = None, 1e18
        for i in vis:
            r = self.visualItemRect(self.item(i))
            c = r.center()
            d = (c.x() - pos.x()) ** 2 + (c.y() - pos.y()) ** 2 * 0.25
            if d < bd:
                best, bd = i, d
        r = self.visualItemRect(self.item(best))
        last = self.visualItemRect(self.item(vis[-1]))
        if pos.y() > last.bottom() or (best == vis[-1] and pos.x() >= r.center().x() and abs(pos.y() - r.center().y()) < r.height()):
            if best == vis[-1] and pos.x() >= r.center().x():
                return vis[-1] + 1, QRect(r.right() - 2, r.top() + 4, 4, r.height() - 8)
        if pos.x() < r.center().x():
            return best, QRect(r.left() - 2, r.top() + 4, 4, r.height() - 8)
        return best + 1, QRect(r.right() - 2, r.top() + 4, 4, r.height() - 8)

    def dragEnterEvent(self, e):
        if self._src is not None:
            e.setDropAction(Qt.MoveAction)
            e.accept()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if self._src is None:
            e.ignore()
            return
        self._pos_glisse = e.position().toPoint()
        _t, rect = self._target(self._pos_glisse)
        self._ind = rect
        if self._vitesse_defilement(self._pos_glisse.y()) and not self._minuterie_defile.isActive():
            self._minuterie_defile.start()
        e.setDropAction(Qt.MoveAction)
        e.accept()
        self.viewport().update()

    def dragLeaveEvent(self, e):
        self._ind = None
        self._arreter_defilement()
        self.viewport().update()

    def dropEvent(self, e):
        src = self._src
        if src is None:
            e.ignore()
            return
        t, _r = self._target(e.position().toPoint())
        self._ind = None
        self._arreter_defilement()
        e.setDropAction(Qt.IgnoreAction)      # on gère le déplacement nous-mêmes
        e.accept()
        new = t - 1 if t > src else t
        if new != src and 0 <= new < self.count():
            self.move_row(src, new)
        self.viewport().update()

    def move_row(self, src: int, new: int):
        it = self.takeItem(src)
        self.insertItem(new, it)
        self.setCurrentRow(new)
        self.reordered.emit(src, new)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._ind is not None:
            p = QPainter(self.viewport())
            p.fillRect(self._ind, QColor(GOLD))
