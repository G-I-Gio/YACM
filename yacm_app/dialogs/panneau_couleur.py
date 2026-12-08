"""Choisir la couleur d'un repère sans quitter l'éditeur de dégradé : code hexadécimal, sélecteur du système, couleurs récentes et couleurs nommées (pack et favoris)."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from yacm_engine import degrade_edition
from yacm_engine.i18n import tr

from ..widgets_peinture import _GrilleCouleurs


class PanneauCouleur(QWidget):
    """`choisie(#rrggbb)` à chaque couleur validée (code saisi puis Entrée, couleur du sélecteur, pastille cliquée)."""

    choisie = Signal(str)

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        rang = QHBoxLayout()
        rang.addWidget(QLabel(tr("Couleur :")))
        self.ed_hex = QLineEdit()
        self.ed_hex.setMaxLength(9)
        self.ed_hex.setPlaceholderText("#rrggbb")
        self.ed_hex.setFixedWidth(90)
        self.ed_hex.editingFinished.connect(self._saisie)
        rang.addWidget(self.ed_hex)
        self.b_autre = QPushButton(tr("Autre couleur…"))
        self.b_autre.clicked.connect(self._systeme)
        rang.addWidget(self.b_autre)
        rang.addStretch()
        lay.addLayout(rang)
        self.lab_erreur = QLabel()
        self.lab_erreur.setObjectName("muted")
        lay.addWidget(self.lab_erreur)
        self.grilles = []
        for titre, couleurs in ((tr("Récentes"), data.couleurs("recentes")), (tr("Couleurs nommées"), self._nommees())):
            lay.addWidget(QLabel(titre))
            g = _GrilleCouleurs(couleurs, data.couleurs("favorites"), favoris_modifiables=False)
            g.choisie.connect(self._pastille)
            lay.addWidget(g)
            self.grilles.append(g)

    def _nommees(self) -> list[str]:
        vues: list[str] = []
        for e in self.data.couleurs_nommees.values():
            c = degrade_edition.hex_valide(e.get("couleur"))
            if c and c not in vues:
                vues.append(c)
        return vues

    def definir(self, couleur: str) -> None:
        """Affiche la couleur du repère choisi (sans émettre)."""
        self.ed_hex.setText(degrade_edition.hex_valide(couleur) or "")
        self.lab_erreur.setText("")

    def _saisie(self) -> None:
        texte = self.ed_hex.text()
        c = degrade_edition.hex_valide(texte)
        if c is None:
            self.lab_erreur.setText(tr("« {t} » n'est pas une couleur (exemple : #c77a00).", t=texte[:20]) if texte.strip() else "")
            return
        self.lab_erreur.setText("")
        self.ed_hex.setText(c)
        self.choisie.emit(c)

    def _systeme(self) -> None:
        c = QColorDialog.getColor(QColor(degrade_edition.hex_valide(self.ed_hex.text()) or "#000000"), self, tr("Couleur du repère"))
        if c.isValid():
            self.ed_hex.setText(c.name())
            self.choisie.emit(c.name())

    def _pastille(self, c: str) -> None:
        self.ed_hex.setText(c)
        self.lab_erreur.setText("")
        self.choisie.emit(c)
