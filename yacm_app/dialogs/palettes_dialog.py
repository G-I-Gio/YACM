"""Fenêtre « Dégradés et couleurs » : toutes les entrées par origine (pack, miennes, fichier) ; nouveau, modifier, dupliquer, renommer, supprimer."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QColorDialog, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QTabWidget,
                               QVBoxLayout, QWidget)

from yacm_engine.i18n import N_, dname, tr

from ..widgets_peinture import swatch_pixmap
from .degrade import GradientDialog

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
        pe = {"type": "degrade", "stops": e["stops"]} if self.genre == "degrades" else {"type": "couleur", "couleur": e["couleur"]}
        verrou = "  🔒" if self.genre == "degrades" and e.get("modifiable") is False and e.get("_origine") == "DATA" else ""
        it = QListWidgetItem(QIcon(swatch_pixmap(pe, 44, 18)), dname(e) + verrou)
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
        if self.genre == "degrades":
            vide = {"type": "degrade", "nom": tr("Mon dégradé"), "stops": [{"pos": 0.0, "couleur": "#ffffff"}, {"pos": 1.0, "couleur": "#808080"}]}
            GradientDialog(self.data, vide, self, mode="nouveau").exec()
            return
        c = QColorDialog.getColor(parent=self, title=tr("Couleur unie"))
        nom, ok = QInputDialog.getText(self, tr("Ajouter aux favoris"), tr("Nom de cette couleur :"), text=c.name().upper()) if c.isValid() else ("", False)
        if ok:
            self.data.save_couleur(c.name(), nom.strip() or c.name().upper())

    def _modifier(self, ident):
        if self.genre == "degrades":
            GradientDialog(self.data, self.data.peinture_degrade(ident), self, mode="bibliotheque", cible_id=ident).exec()
            return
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
            (self.data.renommer_degrade if self.genre == "degrades" else self.data.renommer_couleur)(ident, nom.strip())

    def _supprimer(self, _ident):
        sup = [i for i in self.cibles() if self.data.raison_refus(self.genre, "supprimer", i) is None]
        noms = dict(self.data.entrees_palette(self.genre))
        qui = noms[sup[0]].get("nom", sup[0]) if len(sup) == 1 else tr("{k} entrées", k=len(sup))
        if sup and QMessageBox.question(self, tr("Supprimer"), tr("Supprimer « {n} » de vos entrées ? Les cartes qui l'utilisent ne changent pas.", n=qui)) == QMessageBox.Yes:
            self._cochees -= set(sup)
            self.data.supprimer_entrees(self.genre, sup)


class _OngletDegrades(_Onglet):
    """L'onglet des dégradés : en plus, l'import et l'export d'un fichier CSV (nom ; couleur 1 ; position 1 ; couleur 2 ; position 2)."""

    def __init__(self, data, parent=None):
        super().__init__(data, "degrades", parent)
        rang = QHBoxLayout()
        self.b_import, self.b_export = QPushButton(tr("Importer un CSV…")), QPushButton(tr("Exporter en CSV…"))
        self.b_import.clicked.connect(self.importer_csv)
        self.b_export.clicked.connect(self.exporter_csv)
        rang.addWidget(self.b_import)
        rang.addWidget(self.b_export)
        self.layout().addLayout(rang)
        self._etat()

    def _etat(self):
        super()._etat()
        if hasattr(self, "b_import"):                          # le premier appel vient du constructeur parent, avant la création des boutons
            refus = self.data.raison_refus("degrades", "nouveau")
            self.b_import.setEnabled(refus is None)

    def importer_csv(self):
        chemin, _ = QFileDialog.getOpenFileName(self, tr("Importer des dégradés"), "", tr("Fichiers CSV (*.csv);;Tous les fichiers (*)"))
        if not chemin:
            return
        try:
            lus, erreurs = self.data.lire_degrades_csv(chemin)
        except (OSError, ValueError) as exc:                   # fichier illisible, trop gros ou aux cases démesurées
            QMessageBox.warning(self, tr("Importer des dégradés"), str(exc))
            return
        choisis = lus
        if lus:
            dlg = ImportDegradesDialog(lus, erreurs, self)
            if not dlg.exec():
                return
            choisis = dlg.choisis()
        r = self.data.importer_degrades(choisis)
        self.remplir()
        texte = tr("{a} dégradé(s) ajouté(s), {i} déjà présent(s).", a=r["ajoutes"], i=r["ignores"])
        if erreurs and not lus:
            texte += "\n\n" + tr("Lignes ignorées :") + "\n" + "\n".join(erreurs[:15])
        QMessageBox.information(self, tr("Importer des dégradés"), texte)

    def exporter_csv(self):
        """Exporte les dégradés cochés ; sans case cochée, demande si c'est « les miens » ou « tous »."""
        coches = [i for i in self.cibles()] if self._cochees else None
        origines = ("USERDATA",)
        if coches is None:
            box = QMessageBox(QMessageBox.Question, tr("Exporter des dégradés"), tr("Quels dégradés exporter ?"), parent=self)
            b_miens = box.addButton(tr("Les miens"), QMessageBox.AcceptRole)
            b_tous = box.addButton(tr("Tous (pack compris)"), QMessageBox.AcceptRole)
            box.addButton(tr("Annuler"), QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() not in (b_miens, b_tous):
                return
            origines = ("USERDATA",) if box.clickedButton() is b_miens else ("DATA", "USERDATA")
        chemin, _ = QFileDialog.getSaveFileName(self, tr("Exporter des dégradés"), "degrades.csv", tr("Fichiers CSV (*.csv)"))
        if chemin:
            n = self.data.exporter_degrades_csv(chemin, origines, coches)
            QMessageBox.information(self, tr("Exporter des dégradés"), tr("{n} dégradé(s) exporté(s).", n=n))


class ImportDegradesDialog(QDialog):
    """Choix des dégradés à importer depuis un CSV : une case par dégradé (ceux qui sont déjà à vous sont décochés), aperçu, lignes invalides signalées."""

    def __init__(self, lus: list[dict], erreurs: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Importer des dégradés"))
        self.setMinimumSize(460, 440)
        self.lus = lus
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("Cochez les dégradés à importer :")))
        self.liste = QListWidget()
        for d in lus:
            it = QListWidgetItem(QIcon(swatch_pixmap({"type": "degrade", "stops": d["stops"]}, 44, 18)), d["nom"] + (tr("  (déjà présent)") if d["deja"] else ""))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked if d["deja"] else Qt.Checked)
            self.liste.addItem(it)
        self.liste.itemChanged.connect(lambda *_: self._compte())
        lay.addWidget(self.liste)
        if erreurs:
            avert = QLabel(tr("Lignes ignorées :") + "\n" + "\n".join(erreurs[:10]))
            avert.setObjectName("muted")
            avert.setWordWrap(True)
            lay.addWidget(avert)
        rang = QHBoxLayout()
        for texte, oui in ((tr("Tout cocher"), True), (tr("Tout décocher"), False)):
            b = QPushButton(texte)
            b.clicked.connect(lambda _=False, o=oui: self._tous(o))
            rang.addWidget(b)
        rang.addStretch()
        self.ok = QPushButton()
        self.ok.clicked.connect(self.accept)
        annuler = QPushButton(tr("Annuler"))
        annuler.clicked.connect(self.reject)
        rang.addWidget(self.ok)
        rang.addWidget(annuler)
        lay.addLayout(rang)
        self._compte()

    def _tous(self, oui: bool):
        for i in range(self.liste.count()):
            self.liste.item(i).setCheckState(Qt.Checked if oui else Qt.Unchecked)

    def choisis(self) -> list[dict]:
        return [d for i, d in enumerate(self.lus) if self.liste.item(i).checkState() == Qt.Checked]

    def _compte(self):
        n = len(self.choisis())
        self.ok.setText(tr("Importer ({n})", n=n))
        self.ok.setEnabled(n > 0)


class PalettesDialog(QDialog):
    """Gestion des dégradés et des couleurs nommées : une liste par genre, regroupée par origine."""

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Dégradés et couleurs"))
        self.setMinimumSize(520, 460)
        lay = QVBoxLayout(self)
        self.onglets = QTabWidget()
        self.degrades, self.couleurs = _OngletDegrades(data), _Onglet(data, "couleurs")
        self.onglets.addTab(self.degrades, tr("Dégradés"))
        self.onglets.addTab(self.couleurs, tr("Couleurs"))
        lay.addWidget(self.onglets)
        fermer = QPushButton(tr("Fermer"))
        fermer.clicked.connect(self.accept)
        lay.addWidget(fermer, alignment=Qt.AlignRight)
