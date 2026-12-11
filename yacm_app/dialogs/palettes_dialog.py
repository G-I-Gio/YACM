"""Fenêtre « Bibliothèque de dégradés » : onglet des dégradés (voir `bibliotheque_degrades`) et onglet des couleurs nommées par origine (pack, miennes, fichier)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QColorDialog, QDialog, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QPushButton, QTabWidget,
                               QVBoxLayout, QWidget)

from yacm_engine.i18n import N_, dname, tr
from ..confirmations import confirmer

from ..widgets_peinture import swatch_pixmap
from .bibliotheque_degrades import BibliothequeDegrades

ORIGINES = (("DATA", N_("Du pack")), ("USERDATA", N_("Les miens")), ("FICHIER", N_("Du fichier ouvert")))
ACTIONS = (("nouveau", N_("Nouveau…")), ("modifier", N_("Modifier…")), ("dupliquer", N_("Dupliquer")), ("renommer", N_("Renommer…")), ("supprimer", N_("Supprimer…")))


class _Onglet(QWidget):
    """Une liste (dégradés ou couleurs) avec ses boutons ; chaque bouton refusé dit pourquoi."""

    def __init__(self, data, genre: str, parent=None):
        super().__init__(parent)
        self.data, self.genre = data, genre
        lay = QVBoxLayout(self)
        self.liste = QListWidget()
        self._cochees: set[str] = set()                        # entrées cochées (suppression, export en masse)
        self.liste.currentItemChanged.connect(lambda *_: self._etat())
        self.liste.itemChanged.connect(self._coche)
        lay.addWidget(self.liste)
        self.raison = QLabel()
        self.raison.setObjectName("muted")
        self.raison.setWordWrap(True)
        lay.addWidget(self.raison)
        sel = QHBoxLayout()
        for texte, oui in ((tr("Tout cocher"), True), (tr("Tout décocher"), False)):
            b = QPushButton(texte)
            b.clicked.connect(lambda _=False, o=oui: self.tout_cocher(o))
            sel.addWidget(b)
        sel.addStretch()
        lay.addLayout(sel)
        rang = QHBoxLayout()
        self.boutons: dict[str, QPushButton] = {}
        for cle, texte in ACTIONS:
            b = QPushButton(tr(texte))
            b.clicked.connect(lambda _=False, c=cle: self.agir(c))
            rang.addWidget(b)
            self.boutons[cle] = b
        lay.addLayout(rang)
        self.remplir()

    def _coche(self, it):
        ident = it.data(Qt.UserRole)
        if ident is not None:
            (self._cochees.add if it.checkState() == Qt.Checked else self._cochees.discard)(ident)
            self._etat()

    def cibles(self) -> list[str]:
        """Les entrées visées : celles qui sont cochées, à défaut l'entrée choisie."""
        existantes = {i for i, _ in self.data.entrees_palette(self.genre)}
        cochees = [i for i in dict(self.data.entrees_palette(self.genre)) if i in self._cochees and i in existantes]
        return cochees or ([self.ident()] if self.ident() else [])

    def tout_cocher(self, oui: bool):
        self._cochees = {i for i, _ in self.data.entrees_palette(self.genre)} if oui else set()
        self.remplir()

    def ident(self) -> str | None:
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it else None

    def remplir(self):
        """Recharge la liste (par origine, section en gras) en gardant la sélection si elle existe encore."""
        garde = self.ident()
        self.liste.clear()
        entrees = self.data.entrees_palette(self.genre)
        for origine, titre in ORIGINES:
            lot = [(i, e) for i, e in entrees if e.get("_origine") == origine]
            if lot:
                self._section(tr(titre))
            for ident, e in lot:
                self._entree(ident, e, ident == garde)
        self._etat()

    def _section(self, titre: str):
        it = QListWidgetItem(titre)
        it.setFlags(Qt.NoItemFlags)
        f = it.font()
        f.setBold(True)
        it.setFont(f)
        self.liste.addItem(it)

    def _entree(self, ident: str, e: dict, choisie: bool):
        it = QListWidgetItem(QIcon(swatch_pixmap({"type": "couleur", "couleur": e["couleur"]}, 44, 18)), dname(e))
        it.setData(Qt.UserRole, ident)
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked if ident in self._cochees else Qt.Unchecked)
        self.liste.addItem(it)
        if choisie:
            self.liste.setCurrentItem(it)

    def _refus(self, cle: str) -> str | None:
        """Raison pour laquelle l'action `cle` est refusée maintenant (None si permise). Supprimer et dupliquer visent les entrées cochées, le reste l'entrée choisie."""
        ident = self.ident()
        if cle == "nouveau":
            return self.data.raison_refus(self.genre, "nouveau")
        if cle in ("supprimer", "dupliquer"):
            cibles = self.cibles()
            raisons = [self.data.raison_refus(self.genre, cle, i) for i in cibles]
            return None if any(r is None for r in raisons) else (raisons[0] if raisons else tr("Choisissez d'abord une entrée."))
        return self.data.raison_refus(self.genre, cle, ident) if ident else tr("Choisissez d'abord une entrée.")

    def _etat(self):
        """Grise ce qui est refusé et écrit la raison du premier refus."""
        raison = ""
        for cle, b in self.boutons.items():
            refus = self._refus(cle)
            b.setEnabled(refus is None)
            raison = raison or (refus if (self.ident() or cle == "nouveau" or self._cochees) else "")
        self.raison.setText(raison)

    def agir(self, cle: str):
        getattr(self, f"_{cle}")(self.ident())
        self.remplir()

    def _nouveau(self, _ident):
        c = QColorDialog.getColor(parent=self, title=tr("Couleur unie"))
        nom, ok = QInputDialog.getText(self, tr("Ajouter aux favoris"), tr("Nom de cette couleur :"), text=c.name().upper()) if c.isValid() else ("", False)
        if ok:
            self.data.save_couleur(c.name(), nom.strip() or c.name().upper())

    def _modifier(self, ident):
        c = QColorDialog.getColor(self.data.couleurs_nommees[ident]["couleur"], self, tr("Couleur unie"))
        if c.isValid():
            self.data.modifier_couleur(ident, c.name())

    def _dupliquer(self, _ident):
        for i in self.cibles():
            if self.data.raison_refus(self.genre, "dupliquer", i) is None:
                self.data.dupliquer_entree(self.genre, i)

    def _renommer(self, ident):
        e = dict(self.data.entrees_palette(self.genre))[ident]
        nom, ok = QInputDialog.getText(self, tr("Renommer"), tr("Nom :"), text=e.get("nom", ""))
        if ok and nom.strip():
            self.data.renommer_couleur(ident, nom.strip())

    def _supprimer(self, _ident):
        sup = [i for i in self.cibles() if self.data.raison_refus(self.genre, "supprimer", i) is None]
        noms = dict(self.data.entrees_palette(self.genre))
        qui = noms[sup[0]].get("nom", sup[0]) if len(sup) == 1 else tr("{k} entrées", k=len(sup))
        if sup and confirmer(self, tr("Supprimer"), tr("Supprimer « {n} » de vos entrées ? Les cartes qui l'utilisent ne changent pas.", n=qui)):
            self._cochees -= set(sup)
            self.data.supprimer_entrees(self.genre, sup)


class PalettesDialog(QDialog):
    """La bibliothèque : l'onglet des dégradés (grille filtrable, voir `BibliothequeDegrades`) et celui des couleurs nommées.
    `mode="gestion"` (menu Avancé) : on gère ; `mode="choix"` (depuis le sélecteur de peinture) : « Utiliser ce dégradé » ou un double-clic choisit, `choix()` donne l'identifiant ; `mode="couleur"` : même chose pour une couleur nommée (onglet Couleurs)."""

    def __init__(self, data, parent=None, mode: str = "gestion"):
        super().__init__(parent)
        self.mode, self._choix = mode, None
        self.setWindowTitle(tr("Dégradés et couleurs"))
        self.setMinimumSize(620, 540)
        lay = QVBoxLayout(self)
        self.onglets = QTabWidget()
        self.degrades, self.couleurs = BibliothequeDegrades(data), _Onglet(data, "couleurs")
        self.onglets.addTab(self.degrades, tr("Dégradés"))
        self.onglets.addTab(self.couleurs, tr("Couleurs"))
        lay.addWidget(self.onglets)
        lay.addLayout(self._rang_boutons(mode))
        if mode == "couleur":
            self.onglets.setCurrentIndex(1)

    def _rang_boutons(self, mode: str) -> QHBoxLayout:
        """« Utiliser … » + « Annuler » quand on vient choisir (un dégradé, ou une couleur nommée) ; « Fermer » en gestion."""
        rang = QHBoxLayout()
        rang.addStretch()
        if mode == "gestion":
            fermer = QPushButton(tr("Fermer"))
            fermer.clicked.connect(self.accept)
            rang.addWidget(fermer)
            return rang
        self.b_utiliser = QPushButton(tr("Utiliser cette couleur") if mode == "couleur" else tr("Utiliser ce dégradé"))
        self.b_utiliser.setDefault(True)
        self.b_utiliser.clicked.connect(self._utiliser_courant)
        self.degrades.choisi.connect(self._utiliser)
        self.couleurs.liste.itemDoubleClicked.connect(lambda *_: self._utiliser_courant())
        for sig in (self.degrades.liste.selectionModel().selectionChanged, self.couleurs.liste.currentItemChanged, self.onglets.currentChanged):
            sig.connect(lambda *_: self._etat_utiliser())
        rang.addWidget(self.b_utiliser)
        annuler = QPushButton(tr("Annuler"))
        annuler.clicked.connect(self.reject)
        rang.addWidget(annuler)
        self._etat_utiliser()
        return rang

    def _ident_courant(self):
        if self.mode == "couleur":
            return self.couleurs.ident() if self.onglets.currentIndex() == 1 else None
        return self.degrades.ident()

    def _etat_utiliser(self) -> None:
        self.b_utiliser.setEnabled(self._ident_courant() is not None)

    def _utiliser_courant(self) -> None:
        self._utiliser(self._ident_courant())

    def _utiliser(self, did) -> None:
        if did:
            self._choix = did
            self.accept()

    def choix(self) -> str | None:
        """L'identifiant choisi (le dégradé en mode choix, la couleur nommée en mode couleur) ; None si la fenêtre a été fermée sans choisir."""
        return self._choix
