"""Éditeur de dégradé : barre d'arrêts, aperçu et enregistrement dans la bibliothèque de peintures."""
from __future__ import annotations

import copy

from PySide6.QtCore import QRectF, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QCheckBox, QColorDialog, QDialog, QDialogButtonBox, QDoubleSpinBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget

from yacm_engine.i18n import tr

from ..widgets import GOLD
from .apercus import SamplePreview


class StopBar(QWidget):
    """Barre verticale (haut des lettres → bas) avec des repères déplaçables."""

    changed = Signal()
    selectionChanged = Signal(int)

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

    def color_at(self, pos):
        st = sorted(self.stops, key=lambda s: s["pos"])
        if pos <= st[0]["pos"]:
            return st[0]["couleur"]
        if pos >= st[-1]["pos"]:
            return st[-1]["couleur"]
        for a, b in zip(st, st[1:]):
            if a["pos"] <= pos <= b["pos"]:
                t = (pos - a["pos"]) / max(1e-6, b["pos"] - a["pos"])
                ca, cb = QColor(a["couleur"]), QColor(b["couleur"])
                return QColor(int(ca.red() + (cb.red() - ca.red()) * t), int(ca.green() + (cb.green() - ca.green()) * t),
                              int(ca.blue() + (cb.blue() - ca.blue()) * t)).name()
        return st[0]["couleur"]


class GradientDialog(QDialog):
    """Éditeur de dégradé. `mode` : « nouveau » (enregistré d'office dans mes dégradés), « copie » (modification d'un dégradé appliqué : non enregistré
    sauf demande), « bibliotheque » (modification d'un de mes dégradés de la bibliothèque : remplacé sur place). `cible_id` = le dégradé de la
    bibliothèque dont on part (s'il y en a un) : un dégradé du pack ou d'un fichier n'est jamais écrasé, une copie porte un nom « … (perso) »."""

    def __init__(self, data, peinture: dict, parent=None, mode: str = "nouveau", cible_id: str | None = None):
        super().__init__(parent)
        self.data = data
        self.mode = mode
        self.cible_id = cible_id
        self.origine = (data.degrades.get(cible_id) or {}).get("_origine") if cible_id else None
        peinture = copy.deepcopy(peinture)
        if mode == "copie" and self.origine in ("DATA", "FICHIER") and peinture.get("nom"):
            peinture["nom"] = tr("{n} (perso)", n=peinture["nom"])
        self.setWindowTitle(tr("Éditeur de dégradé"))
        self.setMinimumSize(640, 440)
        self.value = copy.deepcopy(peinture)
        self.stops = self.value["stops"]
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.bar = StopBar(self.stops)
        self.bar.changed.connect(self._changed)
        self.bar.selectionChanged.connect(self._sel)
        top.addWidget(self.bar)
        col = QVBoxLayout()
        self.sample = SamplePreview(lambda: self.value)
        col.addWidget(self.sample, 1)
        info = QLabel(tr("Le haut de la barre = le haut des lettres. Cliquez sur la barre pour ajouter un repère, "
                      "glissez pour le déplacer."))
        info.setObjectName("muted")
        info.setWordWrap(True)
        col.addWidget(info)
        row = QHBoxLayout()
        self.btn_col = QPushButton(tr("Couleur du repère…"))
        self.btn_col.clicked.connect(self._pick)
        self.sp_pos = QDoubleSpinBox()
        self.sp_pos.setRange(0, 100)
        self.sp_pos.setSuffix(" %")
        self.sp_pos.valueChanged.connect(self._pos_edit)
        b_del = QPushButton(tr("Supprimer le repère"))
        b_del.clicked.connect(self._del)
        b_inv = QPushButton(tr("Inverser"))
        b_inv.clicked.connect(self._invert)
        for w in (self.btn_col, self.sp_pos, b_del, b_inv):
            row.addWidget(w)
        col.addLayout(row)
        top.addLayout(col, 1)
        lay.addLayout(top, 1)
        nm = QHBoxLayout()
        nm.addWidget(QLabel(tr("Nom :")))
        self.ed_name = QLineEdit(self.value.get("nom", tr("Mon dégradé")))
        nm.addWidget(self.ed_name, 1)
        self.chk_save = QCheckBox(tr("Enregistrer dans mes dégradés"))
        self.chk_save.setChecked(mode != "copie")
        self.chk_save.setVisible(mode != "bibliotheque")
        nm.addWidget(self.chk_save)
        lay.addLayout(nm)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._sel(0)

    def _changed(self):
        self.sample.update()
        self._sel(self.bar.sel)

    def _sel(self, i):
        if i >= len(self.stops):
            return
        st = self.stops[i]
        self.sp_pos.blockSignals(True)
        self.sp_pos.setValue(st["pos"] * 100)
        self.sp_pos.blockSignals(False)
        self.btn_col.setStyleSheet(f"border-left: 22px solid {st['couleur']};")
        self.bar.update()

    def _pick(self):
        st = self.stops[self.bar.sel]
        c = QColorDialog.getColor(QColor(st["couleur"]), self, tr("Couleur du repère"))
        if c.isValid():
            st["couleur"] = c.name()
            self._changed()

    def _pos_edit(self, v):
        self.stops[self.bar.sel]["pos"] = round(v / 100, 3)
        self.sample.update()
        self.bar.update()

    def _del(self):
        if len(self.stops) > 2:
            del self.stops[self.bar.sel]
            self.bar.sel = 0
            self._changed()

    def _invert(self):
        for st in self.stops:
            st["pos"] = round(1 - st["pos"], 3)
        self._changed()

    def result_value(self) -> dict:
        v = copy.deepcopy(self.value)
        v["nom"] = self.ed_name.text().strip() or tr("Mon dégradé")
        v["stops"] = sorted(v["stops"], key=lambda s: s["pos"])
        return v

    def accept(self):
        v = self.result_value()
        if self.mode == "bibliotheque":
            self.data.save_degrade(v, v["nom"], self.cible_id)
        elif self.chk_save.isChecked():
            did = None
            if self.mode == "copie" and self.origine == "USERDATA":          # une modification de l'un des vôtres : le remplacer ou en faire un nouveau ?
                box = QMessageBox(QMessageBox.Question, tr("Enregistrer le dégradé"),
                                  tr("« {n} » est déjà dans vos dégradés.", n=(self.data.degrades.get(self.cible_id) or {}).get("nom", "")), parent=self)
                b_new = box.addButton(tr("Créer un nouveau dégradé"), QMessageBox.AcceptRole)
                b_rep = box.addButton(tr("Remplacer l'ancien"), QMessageBox.DestructiveRole)
                box.addButton(tr("Annuler"), QMessageBox.RejectRole)
                box.exec()
                if box.clickedButton() is b_rep:
                    did = self.cible_id
                elif box.clickedButton() is not b_new:
                    return
            self.saved_id = self.data.save_degrade(v, v["nom"], did)
        super().accept()
