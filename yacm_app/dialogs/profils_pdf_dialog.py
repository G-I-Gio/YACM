"""Fenêtre « Profils d'impression » : tous les profils d'export PDF par origine (pack, miens, fichier) ; dupliquer, renommer, supprimer, importer et exporter `.yacmprofil`."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout)

from yacm_engine import bibliotheque_profils as bib, profils_pdf as P
from yacm_engine.i18n import N_, tr
from ..confirmations import confirmer

from ..erreurs import afficher_erreur
from ..espace.commun import slugify
from .profil_pdf import LIBELLES_SECTIONS, nom_affiche

ORIGINES = (("DATA", N_("Du pack")), ("USERDATA", N_("Les miens")), ("FICHIER", N_("Du fichier ouvert")))
ACTIONS = (("dupliquer", N_("Dupliquer")), ("renommer", N_("Renommer…")), ("supprimer", N_("Supprimer…")), ("importer", N_("Importer…")), ("exporter", N_("Exporter…")))
FILTRE = N_("Profils d'impression (*{e});;Tous les fichiers (*)")


class ProfilsPdfDialog(QDialog):
    """Gestion des profils d'export PDF ; chaque bouton refusé dit pourquoi."""

    def __init__(self, ws, parent=None):
        super().__init__(parent)
        self.ws = ws
        self.setWindowTitle(tr("Profils d'impression"))
        self.setMinimumSize(520, 460)
        self._cochees: set[str] = set()
        self._biblio: dict = ws.profils_pdf()                  # relue à chaque rafraîchissement de la liste et de l'état des boutons
        lay = QVBoxLayout(self)
        self.liste = QListWidget()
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
        fermer = QPushButton(tr("Fermer"))
        fermer.clicked.connect(self.accept)
        lay.addWidget(fermer, alignment=Qt.AlignRight)
        self.remplir()

    # ------------------------------------------------------------------ liste
    def _coche(self, it):
        pid = it.data(Qt.UserRole)
        if pid is not None:
            (self._cochees.add if it.checkState() == Qt.Checked else self._cochees.discard)(pid)
            self._etat()

    def ident(self) -> str | None:
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it else None

    def cibles(self) -> list[str]:
        """Les profils visés : ceux qui sont cochés, à défaut celui qui est choisi."""
        existants = self._biblio
        cochees = [i for i in existants if i in self._cochees]
        return cochees or ([self.ident()] if self.ident() in existants else [])

    def tout_cocher(self, oui: bool):
        self._cochees = set(self.ws.profils_pdf()) if oui else set()
        self.remplir()

    def remplir(self):
        """Recharge la liste (par origine, titres en gras) en gardant le profil choisi s'il existe encore."""
        garde = self.ident()
        self.liste.blockSignals(True)
        self.liste.clear()
        biblio = self.ws.profils_pdf()
        self._cochees &= set(biblio)
        for origine, titre in ORIGINES:
            lot = [p for p in biblio.values() if p.get("_origine") == origine]
            if lot:
                self._section(tr(titre))
            for p in lot:
                self._entree(p, p["id"] == garde)
        self.liste.blockSignals(False)
        self._etat()

    def _section(self, titre: str):
        it = QListWidgetItem(titre)
        it.setFlags(Qt.NoItemFlags)
        f = it.font()
        f.setBold(True)
        it.setFont(f)
        self.liste.addItem(it)

    def _entree(self, p: dict, choisie: bool):
        verrou = "  🔒" if p.get("_origine") == "DATA" and not bib.modifiable(p) else ""
        it = QListWidgetItem(f"{nom_affiche(p)}{verrou}")
        it.setToolTip(", ".join(tr(LIBELLES_SECTIONS[s]) for s in P.sections_du_profil(p)))
        it.setData(Qt.UserRole, p["id"])
        it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
        it.setCheckState(Qt.Checked if p["id"] in self._cochees else Qt.Unchecked)
        self.liste.addItem(it)
        if choisie:
            self.liste.setCurrentItem(it)

    # ------------------------------------------------------------------ état des boutons
    def _refus(self, cle: str) -> str | None:
        """Raison pour laquelle l'action est refusée maintenant (None si permise). Dupliquer, supprimer et exporter visent les profils cochés, renommer le profil choisi."""
        if cle == "importer":
            return self.ws.raison_refus_profil("importer")
        if cle == "renommer":
            return self.ws.raison_refus_profil("renommer", self.ident(), self._biblio)
        raisons = [self.ws.raison_refus_profil(cle, i, self._biblio) for i in self.cibles()]
        return None if any(r is None for r in raisons) else (raisons[0] if raisons else tr("Choisissez d'abord un profil."))

    def _etat(self):
        """Grise ce qui est refusé et écrit la raison du premier refus."""
        raison = ""
        self._biblio = self.ws.profils_pdf()
        for cle, b in self.boutons.items():
            refus = self._refus(cle)
            b.setEnabled(refus is None)
            raison = raison or (refus if (self.ident() or cle == "importer" or self._cochees) else "")
        self.raison.setText(raison)

    def agir(self, cle: str):
        getattr(self, f"_{cle}")()
        self.remplir()

    # ------------------------------------------------------------------ actions
    def _dupliquer(self):
        for i in self.cibles():
            if self.ws.raison_refus_profil("dupliquer", i, self._biblio) is None:
                self.ws.dupliquer_profil_pdf(i)

    def _renommer(self):
        pid = self.ident()
        p = self.ws.profils_pdf()[pid]
        nom, ok = QInputDialog.getText(self, tr("Renommer"), tr("Nom :"), text=p["nom"])
        if ok and nom.strip():
            self.ws.renommer_profil_pdf(pid, nom.strip())

    def _supprimer(self):
        sup = [i for i in self.cibles() if self.ws.raison_refus_profil("supprimer", i, self._biblio) is None]
        biblio = self.ws.profils_pdf()
        qui = biblio[sup[0]]["nom"] if len(sup) == 1 else tr("{k} profils", k=len(sup))
        if sup and confirmer(self, tr("Supprimer"), tr("Supprimer « {n} » de vos profils ? Les decks qui l'utilisent gardent leurs réglages.", n=qui)):
            self._cochees -= set(sup)
            for i in sup:
                self.ws.supprimer_profil_pdf(i)

    def _importer(self):
        chemins, _ = QFileDialog.getOpenFileNames(self, tr("Importer des profils"), "", tr(FILTRE, e=bib.EXTENSION))
        ajoutes, erreurs = 0, []
        for c in chemins:
            try:
                self.ws.importer_profil_pdf(c)
                ajoutes += 1
            except (ValueError, PermissionError, OSError) as exc:
                erreurs.append(str(exc))
        if chemins:
            QMessageBox.information(self, tr("Importer des profils"), "\n".join([tr("{n} profil(s) ajouté(s).", n=ajoutes), *erreurs[:10]]))

    def _exporter(self):
        """Un profil : on choisit le fichier ; plusieurs : on choisit le dossier (un fichier par profil)."""
        cibles = self.cibles()
        biblio = self.ws.profils_pdf()
        if len(cibles) == 1:
            nom = slugify(biblio[cibles[0]]["nom"]) or "profil"
            chemin, _ = QFileDialog.getSaveFileName(self, tr("Exporter un profil"), nom + bib.EXTENSION, tr(FILTRE, e=bib.EXTENSION))
            chemins = {cibles[0]: Path(chemin)} if chemin else {}
        else:
            dossier = QFileDialog.getExistingDirectory(self, tr("Exporter des profils"))
            chemins = {i: Path(dossier) / f"{i}{bib.EXTENSION}" for i in cibles} if dossier else {}
        try:
            for i, c in chemins.items():
                self.ws.exporter_profil_pdf(i, c)
        except OSError as exc:
            afficher_erreur(self, tr("Exporter des profils"), exc)
            return
        if chemins:
            QMessageBox.information(self, tr("Exporter des profils"), tr("{n} profil(s) exporté(s).", n=len(chemins)))
