"""Aperçu avec la poignée du « point de rotation » d'un arc de cercle (élément dont le cadre porte `pivot`) : glisser la poignée déplace le centre du cercle."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPen

from .apercu_aimant import PreviewAimant
from .widgets import GOLD


class PreviewPivot(PreviewAimant):
    RAYON_POIGNEE = 7

    def _hit_handle(self, it, p):
        pv = it.get("pivot")
        if pv and math.hypot(pv[0] - p.x(), pv[1] - p.y()) <= self.TOL / self._geom_dessin()[0]:
            return "pivot"
        return super()._hit_handle(it, p)

    def _do_drag(self, p, e, final):
        if not self._drag or self._drag["mode"] != "pivot":
            return super()._do_drag(p, e, final)
        g = self._drag["g0"]
        self.geometryChanged.emit(self._drag["key"], {"cx": g["cx"], "cy": g["cy"], "w": g["w"], "h": g["h"], "rot": g["rot"], "pivot": (p.x(), p.y())}, final)
        return None

    def _draw_outline(self, p, it, s, ox, oy, selected):
        super()._draw_outline(p, it, s, ox, oy, selected)
        pv = it.get("pivot")
        if pv and selected and not self.locks.get(it["key"], False):
            c = QPointF(ox + pv[0] * s, oy + pv[1] * s)
            p.save()
            p.setPen(QPen(QColor("#1c1b19"), 1.2))
            p.setBrush(QColor(GOLD))
            p.drawEllipse(c, self.RAYON_POIGNEE, self.RAYON_POIGNEE)
            p.setPen(QPen(QColor("#1c1b19"), 1.4, Qt.SolidLine))
            p.drawLine(QPointF(c.x() - 4, c.y()), QPointF(c.x() + 4, c.y()))
            p.drawLine(QPointF(c.x(), c.y() - 4), QPointF(c.x(), c.y() + 4))
            p.restore()
