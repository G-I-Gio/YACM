"""Bibliothèque des liaisons de la carte : noms, identifiants, éléments liés (ajout et retrait)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout)

from yacm_engine.i18n import tr
from ..combo_recherche import ComboRecherche


class LiaisonsDialog(QDialog):
    """Les changements s'appliquent tout de suite à la carte (une étape d'historique chacun)."""

    def __init__(self, fen):
        super().__init__(fen)
        self.fen = fen
        self.setWindowTitle(tr("Gérer les liaisons"))
        self.resize(720, 420)
        self._fiches: list[dict] = []
        lay = QVBoxLayout(self)
        intro = QLabel(tr("Les éléments d'une même liaison se déplacent ensemble. Les liaisons d'objets appartiennent à la carte ; celles des éléments du type se modifient dans l'éditeur de type."))
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        lay.addWidget(intro)
        corps = QHBoxLayout()
        self.liste = QListWidget()
        self.liste.setMaximumWidth(260)
        self.liste.currentRowChanged.connect(self._afficher)
        corps.addWidget(self.liste)
        corps.addLayout(self._build_detail(), 1)
        lay.addLayout(corps, 1)
        b = QPushButton(tr("Fermer"))
        b.clicked.connect(self.accept)
        pied = QHBoxLayout()
        pied.addStretch(1)
        pied.addWidget(b)
        lay.addLayout(pied)
        self._remplir()

    def _build_detail(self) -> QVBoxLayout:
        v = QVBoxLayout()
        ligne = QHBoxLayout()
        self.ed_nom = QLineEdit()
        self.ed_nom.setPlaceholderText(tr("Nom de la liaison"))
        self.ed_nom.editingFinished.connect(self._renommer)
        ligne.addWidget(self.ed_nom, 1)
        self.lbl_id = QLabel("")
        self.lbl_id.setObjectName("muted")
        ligne.addWidget(self.lbl_id)
        v.addLayout(ligne)
        v.addWidget(QLabel(tr("Éléments liés")))
        self.membres = QListWidget()
        v.addWidget(self.membres, 1)
        self.b_retirer = QPushButton(tr("Retirer de la liaison"))
        self.b_retirer.clicked.connect(self._retirer)
        v.addWidget(self.b_retirer)
        ajout = QHBoxLayout()
        self.cb_ajout = ComboRecherche(invite=tr("Rechercher un élément…"))
        ajout.addWidget(self.cb_ajout, 1)
        self.b_ajouter = QPushButton(tr("Ajouter à la liaison"))
        self.b_ajouter.clicked.connect(self._ajouter)
        ajout.addWidget(self.b_ajouter)
        v.addLayout(ajout)
        self.lbl_info = QLabel("")
        self.lbl_info.setObjectName("muted")
        self.lbl_info.setWordWrap(True)
        v.addWidget(self.lbl_info)
        return v

    def _courante(self) -> dict | None:
        i = self.liste.currentRow()
        return self._fiches[i] if 0 <= i < len(self._fiches) else None

    def _remplir(self, garder: str | None = None) -> None:
        self._fiches = self.fen.liaisons_fiches()
        self.liste.blockSignals(True)
        self.liste.clear()
        for f in self._fiches:
            it = QListWidgetItem(tr("{nom}  ·  {n} élément(s)", nom=f["nom"], n=len(f["membres"])))
            it.setData(Qt.UserRole, f["id"])
            self.liste.addItem(it)
        self.liste.blockSignals(False)
        ids = [f["id"] for f in self._fiches]
        self.liste.setCurrentRow(ids.index(garder) if garder in ids else (0 if ids else -1))
        self._afficher()

    def _afficher(self, *_) -> None:
        f = self._courante()
        modifiable = f is not None and f["modifiable"]
        for w in (self.ed_nom, self.b_retirer, self.cb_ajout, self.b_ajouter):
            w.setEnabled(modifiable)
        self.membres.setEnabled(f is not None)
        self.membres.clear()
        self.cb_ajout.clear()
        self.ed_nom.setText(f["nom"] if f else "")
        self.lbl_id.setText(f["id"].partition(":")[2] if f else "")
        self.lbl_info.setText("" if f is None or f["modifiable"] else tr("Cette liaison appartient au type : ouvrez l'éditeur de type pour la modifier."))
        if f is None:
            return
        for k, nom in f["membres"]:
            it = QListWidgetItem(nom)
            it.setData(Qt.UserRole, k)
            self.membres.addItem(it)
        for k, nom in f["candidats"]:
            self.cb_ajout.addItem(nom, k)

    def _renommer(self) -> None:
        f = self._courante()
        if f and f["modifiable"] and self.ed_nom.text().strip() and self.ed_nom.text().strip() != f["nom"]:
            self.fen.liaison_renommer(f["id"], self.ed_nom.text())
            self._remplir(f["id"])

    def _retirer(self) -> None:
        f, it = self._courante(), self.membres.currentItem()
        if f and it is not None:
            self.fen.liaison_membre(it.data(Qt.UserRole), None)
            self._remplir(f["id"])

    def _ajouter(self) -> None:
        f, cle = self._courante(), self.cb_ajout.currentData()
        if f and cle:
            self.fen.liaison_membre(cle, f["id"])
            self._remplir(f["id"])
