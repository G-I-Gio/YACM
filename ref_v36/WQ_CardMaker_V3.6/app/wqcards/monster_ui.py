"""Éditeur d'un monstre : nom, 10 stats fixes, pièce d'or, jets pour toucher (auto ou manuels)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget

from .i18n import tr
from .monster import STATS


class MonsterEditor(QWidget):
    changed = Signal()

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self._loading = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        self.f_nom = QLineEdit()
        self.f_nom.setPlaceholderText(tr("affiché en mode 2 monstres"))
        self.f_nom.textChanged.connect(self._edited)
        lab = QLabel(tr("Nom"))
        lab.setObjectName("fieldLabel")
        lay.addWidget(lab)
        lay.addWidget(self.f_nom)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        self.f_stat: dict[str, QLineEdit] = {}
        for r, (key, label) in enumerate(STATS):
            grid.addWidget(QLabel(tr(label)), r, 0)
            e = QLineEdit()
            e.setMaximumWidth(150)
            e.textChanged.connect(self._stat_edited)
            grid.addWidget(e, r, 1)
            self.f_stat[key] = e
        grid.setColumnStretch(2, 1)
        self.w_stats = QWidget()
        grid.setContentsMargins(0, 0, 0, 0)
        self.w_stats.setLayout(grid)
        lay.addWidget(self.w_stats)

        row = QHBoxLayout()
        self.chk_or = QCheckBox(tr("Pièce d'or — valeur :"))
        self.chk_or.toggled.connect(self._or_toggled)
        self.f_or = QLineEdit()
        self.f_or.setMaximumWidth(110)
        self.f_or.textChanged.connect(self._edited)
        row.addWidget(self.chk_or)
        row.addStretch(1)
        row.addWidget(self.f_or)
        row.setContentsMargins(0, 0, 0, 0)
        self.w_gold = QWidget()
        self.w_gold.setLayout(row)
        lay.addWidget(self.w_gold)

        self.chk_auto = QCheckBox(tr("Jets pour toucher automatiques (selon le Combat)"))
        self.chk_auto.toggled.connect(self._auto_toggled)
        self.w_hits = QWidget()
        hl = QVBoxLayout(self.w_hits)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(6)
        hl.addWidget(self.chk_auto)
        tg = QGridLayout()
        tg.setHorizontalSpacing(4)
        tg.setVerticalSpacing(2)
        self.f_hit: list[QLineEdit] = []
        for c in range(10):
            tg.addWidget(QLabel(str(c + 1)), 0 if c < 5 else 2, c % 5, Qt.AlignHCenter)
            e = QLineEdit()
            e.setMaximumWidth(48)
            e.setAlignment(Qt.AlignCenter)
            e.textChanged.connect(self._edited)
            tg.addWidget(e, 1 if c < 5 else 3, c % 5)
            self.f_hit.append(e)
        tg.setColumnStretch(5, 1)
        hl.addLayout(tg)
        hint = QLabel(tr("Colonnes : Combat de l'adversaire, de 1 à 10."))
        hint.setObjectName("muted")
        hl.addWidget(hint)
        lay.addWidget(self.w_hits)

    def set_parts(self, stats: bool, gold: str):
        """Éléments du modèle : tableau de stats / jets pour toucher, pièce d'or (« oui » : case masquée et cochée)."""
        self.w_stats.setVisible(stats)
        self.w_hits.setVisible(stats)
        self.w_gold.setVisible(gold != "non")
        self.chk_or.setVisible(gold == "option")
        self._gold = gold

    # ------------------------------------------------------------------ modèle <-> widgets
    def set_monster(self, m: dict | None):
        m = m or self.data.new_monster()
        self._loading = True
        self.f_nom.setText(m.get("nom", ""))
        for key, e in self.f_stat.items():
            e.setText(str((m.get("stats") or {}).get(key, "")))
        self._or_saved = str(m.get("or", ""))
        self.chk_or.setChecked(bool(str(m.get("or", "")).strip()) or getattr(self, "_gold", "option") == "oui")
        self.f_or.setText(str(m.get("or", "")))
        self.f_or.setEnabled(self.chk_or.isChecked())
        self.chk_auto.setChecked(bool(m.get("toucher_auto", True)))
        manual = [str(x) for x in (m.get("toucher") or [])][:10]
        manual += [""] * (10 - len(manual))
        for e, v in zip(self.f_hit, manual):
            e.setText(v)
        self._loading = False
        self._refresh_hits()

    def get(self) -> dict:
        auto = self.chk_auto.isChecked()
        return {"nom": self.f_nom.text(),
                "stats": {k: e.text() for k, e in self.f_stat.items()},
                "or": (getattr(self, "_or_saved", "") if getattr(self, "_gold", "option") == "non"
                       else self.f_or.text() if self.chk_or.isChecked() else ""),
                "toucher_auto": auto,
                "toucher": [e.text() for e in self.f_hit]}

    # ------------------------------------------------------------------ interactions
    def _refresh_hits(self):
        """Auto : les cases montrent (et verrouillent) les jets calculés ; manuel : elles sont libres."""
        auto = self.chk_auto.isChecked()
        self._loading = True
        if auto:
            for e, v in zip(self.f_hit, self.data.toucher_de(self.f_stat["combat"].text())):
                e.setText(v)
        for e in self.f_hit:
            e.setEnabled(not auto)
        self._loading = False

    def _stat_edited(self, *_):
        if self._loading:
            return
        if self.chk_auto.isChecked():
            self._refresh_hits()
        self.changed.emit()

    def _or_toggled(self, on):
        self.f_or.setEnabled(on)
        if on and not self.f_or.text().strip() and not self._loading:
            self.f_or.setText("0")
        self._edited()

    def _auto_toggled(self, on):
        if self._loading:
            return
        if on:
            self._refresh_hits()
        else:                                   # on repart des valeurs calculées pour les corriger
            for e in self.f_hit:
                e.setEnabled(True)
        self.changed.emit()

    def _edited(self, *_):
        if not self._loading:
            self.changed.emit()
