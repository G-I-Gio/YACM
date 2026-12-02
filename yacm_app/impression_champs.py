"""Champs de la fenêtre d'export impression : résolution (valeurs usuelles ou personnalisée) et prolongement des traits de coupe."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QSpinBox, QWidget

from yacm_engine import impression as imp
from yacm_engine.i18n import tr

DPI_USUELS = (150, 300, 600, 800, 1200)   # le reste = « Personnalisé… »


class ChampsImpressionMixin:
    def _champs_forme_reperes(self, f4, cfg, base):
        """Forme des repères de coupe et prolongement des traits jusqu'aux bords de la page."""
        self.cb_rep_mode = QComboBox()
        for k, t in (("tirets", tr("Tirets (pointillé autour de la carte)")), ("croix", tr("Croix sur chaque angle de coupe")),
                     ("coins", tr("Traits courts dans le prolongement de la coupe"))):
            self.cb_rep_mode.addItem(t, k)
        self.cb_rep_mode.setCurrentIndex(max(0, self.cb_rep_mode.findData(cfg.get("reperes_mode", base["reperes_mode"]))))
        self.cb_rep_mode.setToolTip(tr("Forme des repères, posés dans le fond perdu."))
        f4.addRow(tr("Forme"), self.cb_rep_mode)
        f4.addRow(self._champ_prolonger(cfg))

    def _champ_prolonger(self, cfg):
        self.chk_prolonger = QCheckBox(tr("Prolonger les traits de coupe jusqu'aux bords de la page"))
        self.chk_prolonger.setChecked(bool(cfg.get("reperes_prolonger", False)))
        self.chk_prolonger.setToolTip(tr("Chaque ligne de coupe continue dans la marge jusqu'au bord de la feuille : pratique pour suivre la règle ou le massicot."))
        return self.chk_prolonger

    def _champ_dpi(self, dpi):
        """Résolution : valeurs usuelles, ou « Personnalisé… » (champ numérique entre DPI_MIN et DPI_MAX)."""
        self.cb_dpi = QComboBox()
        for d in DPI_USUELS:
            self.cb_dpi.addItem(tr("{d} dpi", d=d), d)
        self.cb_dpi.addItem(tr("Personnalisé…"), 0)
        self.sp_dpi = QSpinBox()
        self.sp_dpi.setRange(imp.DPI_MIN, imp.DPI_MAX)
        self.sp_dpi.setSuffix(" dpi")
        dpi = imp.borner_dpi(dpi)
        self.sp_dpi.setValue(dpi)
        self.cb_dpi.setCurrentIndex(self.cb_dpi.findData(dpi if dpi in DPI_USUELS else 0))
        self.sp_dpi.setVisible(self.cb_dpi.currentData() == 0)
        self.cb_dpi.currentIndexChanged.connect(lambda *_: self.sp_dpi.setVisible(self.cb_dpi.currentData() == 0))
        ligne = QWidget()
        h = QHBoxLayout(ligne)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.cb_dpi, 1)
        h.addWidget(self.sp_dpi)
        return ligne

    def _dpi(self) -> int:
        d = self.cb_dpi.currentData()
        return d if d else self.sp_dpi.value()
