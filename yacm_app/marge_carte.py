"""Section « Marge » de l'onglet Style (marge du dessin dans la carte, propre à cette carte ou héritée)."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

from yacm_engine.i18n import tr
from .widgets import _row


RAYON_PAR_DEFAUT = 24            # rayon proposé quand on coche « Arrondir les coins » (px de la carte)


class MargeCarte:
    """Section « Marge » de l'onglet Style : marge du dessin dans la carte, propre à cette carte ou héritée (pack › type › style).
    Case décochée = valeur héritée (affichée, non modifiable) ; cochée = valeur de la carte (`card["marge"]` : `px`, `couleur` « auto » ou #rrggbb, `rayon` des coins du dessin, absent ou 0 = coins droits)."""

    def __init__(self, panels):
        self.panels, self.visible, self.kind = panels, True, "style"
        self.ctx = self
        self.id, self.spec = "_marge", {}
        self.own_label = None
        self.widget = QWidget()
        lay = QVBoxLayout(self.widget)
        lay.setContentsMargins(0, 0, 0, 0)
        self.chk = QCheckBox(tr("Marge propre à cette carte"))
        self.lbl = QLabel("")
        self.lbl.setStyleSheet("color:#8d8576;")
        self.lbl.setWordWrap(True)
        self.spin = QDoubleSpinBox()
        self.spin.setDecimals(0)
        self.spin.setRange(0, 60)
        self.spin.setSuffix(" px")
        self.cb = QComboBox()
        self.cb.addItem(tr("Couleur automatique (bords haut et bas)"), "auto")
        self.cb.addItem(tr("Couleur choisie"), "choisie")
        self.chk_r = QCheckBox(tr("Arrondir les coins"))
        self.spin_r = QDoubleSpinBox()
        self.spin_r.setDecimals(0)
        self.spin_r.setRange(1, 300)
        self.spin_r.setValue(RAYON_PAR_DEFAUT)
        self.spin_r.setSuffix(" px")
        self.btn = QPushButton("  ")
        self.btn.setFixedWidth(50)
        self.couleur = "#000000"
        r = QHBoxLayout()
        r.addWidget(self.cb, 1)
        r.addWidget(self.btn)
        lay.addWidget(self.chk)
        lay.addWidget(self.lbl)
        lay.addWidget(_row(tr("Épaisseur"), self.spin))
        lay.addLayout(r)
        lay.addWidget(self.chk_r)
        lay.addWidget(_row(tr("Rayon"), self.spin_r))
        self.chk.toggled.connect(self._edite)
        self.chk_r.toggled.connect(self._edite)
        self.spin_r.valueChanged.connect(self._edite)
        self.spin.valueChanged.connect(self._edite)
        self.cb.currentIndexChanged.connect(self._edite)
        self.btn.clicked.connect(self._choisir)

    def edited(self, fw, commit_key=None):
        self.panels.edited(fw, commit_key)

    def _choisir(self):
        from .widgets_peinture import choisir_couleur
        c = choisir_couleur(self.panels.win.data, self.btn, self.couleur, tr("Couleur de la marge"))
        if c:
            self.couleur = c
            self.cb.setCurrentIndex(1)
            self._edite()

    def _edite(self, *_):
        self._etat()
        if not self.panels.win._loading:
            self.panels.edited(self, None)

    def _etat(self):
        own = self.chk.isChecked()
        if not own and getattr(self, "_h", None):                 # héritée : on affiche la valeur héritée
            for w in (self.spin, self.cb, self.chk_r, self.spin_r):
                w.blockSignals(True)
            self.spin.setValue(self._h["px"])
            self.chk_r.setChecked(self._h["rayon"] > 0)
            self.spin_r.setValue(self._h["rayon"] or RAYON_PAR_DEFAUT)
            self.cb.setCurrentIndex(0 if self._h["couleur"] == "auto" else 1)
            if self._h["couleur"] != "auto":
                self.couleur = self._h["couleur"]
            for w in (self.spin, self.cb, self.chk_r, self.spin_r):
                w.blockSignals(False)
        self.spin.setEnabled(own)
        self.cb.setEnabled(own)
        avec_marge = self.spin.value() > 0                         # sans marge, pas de coins à arrondir
        self.chk_r.setEnabled(own and avec_marge)
        self.spin_r.setEnabled(own and avec_marge and self.chk_r.isChecked())
        self.btn.setEnabled(own and self.cb.currentData() == "choisie")
        self.btn.setStyleSheet(f"QPushButton{{background:{self.couleur};}}")      # ciblé : sans sélecteur, la couleur gagnerait les fenêtres filles

    def load(self, card):
        from yacm_engine.graph import marge_heritee, _marge_valide
        pack = self.panels.win.data.pack
        h = self._h = marge_heritee(card, pack, "style")
        propre = _marge_valide(card.get("marge"))
        eff = {**h, **propre}
        for w in (self.chk, self.spin, self.cb, self.chk_r, self.spin_r):
            w.blockSignals(True)
        self.chk.setChecked(bool(propre))
        self.spin.setValue(eff["px"])
        self.chk_r.setChecked(eff["rayon"] > 0)
        self.spin_r.setValue(eff["rayon"] or RAYON_PAR_DEFAUT)
        self.couleur = eff["couleur"] if eff["couleur"] != "auto" else self.couleur
        self.cb.setCurrentIndex(0 if eff["couleur"] == "auto" else 1)
        for w in (self.chk, self.spin, self.cb, self.chk_r, self.spin_r):
            w.blockSignals(False)
        coins = " " + tr("Coins arrondis : {r:g} px.", r=h["rayon"]) if h["rayon"] > 0 else ""
        self.lbl.setText(tr("Héritée : {px:g} px, couleur {c}.", px=h["px"], c=tr("automatique") if h["couleur"] == "auto" else h["couleur"]) + coins)
        self._etat()

    def apply(self, card):
        if not self.chk.isChecked():
            card.pop("marge", None)
            return
        marge = {"px": float(self.spin.value()), "couleur": "auto" if self.cb.currentData() == "auto" else self.couleur}
        if self.chk_r.isChecked() and self.spin.value() > 0:
            marge["rayon"] = float(self.spin_r.value())
        elif (getattr(self, "_h", None) or {}).get("rayon", 0) > 0:        # coins droits voulus alors que le style les arrondit : on le dit
            marge["rayon"] = 0.0
        card["marge"] = marge

    def set_states(self, el):
        self.widget.setVisible(True)

    def show_sizes(self, sizes):
        pass

    def maj_dependances(self, card):
        pass
