"""Fenêtre « Collections » : toutes les collections du pack, ce qu'elles contiennent, qui les lit, les droits de l'utilisateur ; ses propres entrées, celles du fichier ouvert et,
pour l'auteur d'un pack installé, la création et les réglages des collections (nom, « Autre… », droits) et leurs entrées."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QVBoxLayout)

from yacm_engine import collections_auteur as ca
from yacm_engine import collections_edition as ce
from yacm_engine import collections_pack as cp
from yacm_engine.i18n import tr
from ..confirmations import confirmer

from ..choix_collection import valeurs_utilisees
from .collection_auteur_dialog import CollectionAuteurDialog
from .collection_dialog import CollectionDialog


class ReglagesCollectionDialog(QDialog):
    """Nom, description, choix « Autre… » et droits d'une collection. Résultat dans `valeurs` : nom, description, autre, droits."""

    def __init__(self, col: dict | None, parent=None):
        super().__init__(parent)
        col = col or {"nom": "", "description": "", "autre": "Autre…", "droits": {d: True for d in cp.DROITS}}
        self.setWindowTitle(tr("Réglages de la collection") if col["nom"] else tr("Nouvelle collection"))
        self.valeurs: dict = {}
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.nom, self.description = QLineEdit(col["nom"]), QLineEdit(col["description"])
        form.addRow(tr("Nom :"), self.nom)
        form.addRow(tr("Description :"), self.description)
        lay.addLayout(form)
        self.case_autre = QCheckBox(tr("Proposer un choix « Autre » par défaut, nommé :"))
        self.case_autre.setChecked(bool(col["autre"]))
        self.autre = QLineEdit(col["autre"] or tr("Autre…"))
        self.autre.setEnabled(bool(col["autre"]))
        self.case_autre.toggled.connect(self.autre.setEnabled)
        ligne = QHBoxLayout()
        ligne.addWidget(self.case_autre)
        ligne.addWidget(self.autre, 1)
        lay.addLayout(ligne)
        lay.addWidget(QLabel(tr("Ce que l'utilisateur peut faire :")))
        self.droits = {}
        for d, texte in (("ajouter", tr("Ajouter des entrées")), ("modifier", tr("Modifier les entrées du pack (nom, image, texte, ordre)")),
                         ("masquer", tr("Masquer des entrées")), ("supprimer", tr("Supprimer ses propres entrées"))):
            c = QCheckBox(texte)
            c.setChecked(col["droits"][d])
            lay.addWidget(c)
            self.droits[d] = c
        boutons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        boutons.accepted.connect(self._valider)
        boutons.rejected.connect(self.reject)
        lay.addWidget(boutons)

    def _valider(self) -> None:
        if not self.nom.text().strip():
            QMessageBox.warning(self, self.windowTitle(), tr("La collection doit avoir un nom."))
            return
        self.valeurs = {"nom": self.nom.text().strip(), "description": self.description.text().strip(),
                        "autre": self.autre.text().strip() if self.case_autre.isChecked() else "", "droits": {d: c.isChecked() for d, c in self.droits.items()}}
        self.accept()


class CollectionsDialog(QDialog):
    """`win` : la fenêtre principale (pack, carte ouverte, projet). `modifiee()` : les collections ont-elles changé depuis l'ouverture ?"""

    def __init__(self, win):
        super().__init__(win)
        self.win, self.pack = win, win.data.pack
        self.version_initiale = self.pack.collections_version
        self.setWindowTitle(tr("Collections du pack « {p} »", p=self.pack.nom))
        self.resize(760, 460)
        lay = QVBoxLayout(self)
        corps = QHBoxLayout()
        self.liste = QListWidget()
        self.liste.setMaximumWidth(260)
        self.liste.currentRowChanged.connect(lambda *_: self._montrer())
        corps.addWidget(self.liste)
        droite = QVBoxLayout()
        self.fiche = QLabel()
        self.fiche.setWordWrap(True)
        self.fiche.setTextFormat(Qt.RichText)
        self.fiche.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        droite.addWidget(self.fiche, 1)
        self.boutons: dict[str, QPushButton] = {}
        for cle, texte, action in (("entrees", tr("Mes entrées…"), self._entrees), ("tout", tr("Tout importer du fichier"), self._tout_importer),
                                   ("nouvelle", tr("Nouvelle collection…"), self._nouvelle), ("reglages", tr("Réglages…"), self._reglages),
                                   ("auteur", tr("Entrées du pack…"), self._entrees_pack), ("supprimer", tr("Supprimer la collection…"), self._supprimer)):
            b = QPushButton(texte)
            b.clicked.connect(lambda _=False, a=action: a())
            droite.addWidget(b)
            self.boutons[cle] = b
        corps.addLayout(droite, 1)
        lay.addLayout(corps, 1)
        self.note = QLabel("" if ca.modifiable(self.pack) else tr("Ce pack est livré avec YACM : ses collections sont en lecture seule. Vos propres entrées restent modifiables."))
        self.note.setWordWrap(True)
        self.note.setObjectName("muted")
        lay.addWidget(self.note)
        fermer = QDialogButtonBox(QDialogButtonBox.Close)
        fermer.rejected.connect(self.accept)
        lay.addWidget(fermer)
        self._remplir()

    # ------------------------------------------------------------------ présentation
    def _cid(self) -> str | None:
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it is not None else None

    def _remplir(self, garde: str | None = None) -> None:
        garde = garde or self._cid()
        self.liste.blockSignals(True)
        self.liste.clear()
        for cid in sorted(self.pack.collections_def, key=lambda c: self.pack.collections_def[c]["nom"].lower()):
            col = self.pack.collection(cid)
            it = QListWidgetItem(tr("{n} ({k})", n=col["nom"], k=sum(not e.get("libre") for e in col["entrees"])))
            it.setData(Qt.UserRole, cid)
            self.liste.addItem(it)
            if cid == garde:
                self.liste.setCurrentItem(it)
        self.liste.blockSignals(False)
        if self.liste.currentItem() is None and self.liste.count():
            self.liste.setCurrentRow(0)
        self._montrer()

    def _montrer(self) -> None:
        cid = self._cid()
        editable = ca.modifiable(self.pack)
        for cle in ("nouvelle",):
            self.boutons[cle].setVisible(editable)
        for cle in ("reglages", "auteur", "supprimer"):
            self.boutons[cle].setVisible(editable)
            self.boutons[cle].setEnabled(cid is not None)
        self.boutons["entrees"].setEnabled(cid is not None and bool(self.pack.user))
        if cid is None:
            self.fiche.setText(tr("Ce pack n'a aucune collection."))
            self.boutons["tout"].setVisible(False)
            return
        col = self.pack.collection(cid)
        du_fichier = sum(e.get("origine") == "fichier" for e in col["entrees"])
        self.boutons["tout"].setVisible(du_fichier > 0)
        self.boutons["tout"].setEnabled(col["droits"]["ajouter"])
        lus = ca.lecteurs(self.pack, cid)
        perso = len(cp.lire_delta(self.pack, cid)["ajouts"]) if self.pack.user else 0
        html = f"<h3>{col['nom']}</h3>"
        if col["description"]:
            html += f"<p>{col['description']}</p>"
        html += f"<p>{tr('{n} entrée(s), dont {m} ajoutée(s) par vous et {f} venant du fichier ouvert.', n=sum(not e.get('libre') for e in col['entrees']), m=perso, f=du_fichier)}<br>"
        html += (tr("Choix « Autre » par défaut : {a}", a=col["autre"]) if col["autre"] else tr("Pas de choix « Autre » par défaut")) + "<br>"
        html += CollectionDialog._ligne_droits(col["droits"]) + "</p>"
        html += "<p>" + (tr("Lue par : {l}", l=", ".join(f"{t} › {e}" for t, e in lus)) if lus else tr("Aucun élément ne la lit pour l'instant.")) + "</p>"
        self.fiche.setText(html)

    # ------------------------------------------------------------------ actions de l'utilisateur
    def _entrees(self) -> None:
        cid = self._cid()
        if cid:
            CollectionDialog(self.pack, cid, self, utilisees=self._utilisees, data=self.win.data).exec()
            self._remplir()

    def _utilisees(self) -> set:
        return valeurs_utilisees(self.win.data, self.win.card)

    def _faire(self, action) -> bool:
        try:
            action()
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, self.windowTitle(), str(exc))
            return False
        return True

    def _tout_importer(self) -> None:
        cid, n = self._cid(), []
        if cid and self._faire(lambda: n.append(ce.adopter(self.pack, cid))):
            QMessageBox.information(self, self.windowTitle(), tr("{n} entrée(s) importée(s) dans votre collection : elles y restent quand le fichier est fermé.", n=n[0]))
            self._remplir()

    # ------------------------------------------------------------------ actions de l'auteur du pack
    def _nouvelle(self) -> None:
        dlg = ReglagesCollectionDialog(None, self)
        n = []
        if dlg.exec() == QDialog.Accepted and self._faire(lambda: n.append(ca.creer_collection(self.pack, **dlg.valeurs))):
            self._remplir(n[0])

    def _reglages(self) -> None:
        cid = self._cid()
        if not cid:
            return
        dlg = ReglagesCollectionDialog(self.pack.collection(cid), self)
        if dlg.exec() == QDialog.Accepted and self._faire(lambda: ca.reglages_collection(self.pack, cid, **dlg.valeurs)):
            self._remplir()

    def _entrees_pack(self) -> None:
        cid = self._cid()
        if cid:
            CollectionAuteurDialog(self.pack, cid, self, utilisees=self._utilisees).exec()
            self._remplir()

    def _supprimer(self) -> None:
        cid = self._cid()
        if not cid:
            return
        rep = confirmer(self, self.windowTitle(), tr("Supprimer la collection « {n} » du pack ? Les entrées que l'utilisateur y a ajoutées restent sur son disque.", n=self.pack.collection(cid)["nom"]))
        if rep and self._faire(lambda: ca.supprimer_collection(self.pack, cid)):
            self._remplir()

    def modifiee(self) -> bool:
        return self.pack.collections_version != self.version_initiale
