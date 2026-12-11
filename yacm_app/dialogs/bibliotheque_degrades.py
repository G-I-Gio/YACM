"""Onglet « Dégradés » de la bibliothèque : grille de pastilles filtrable (recherche, origine, groupe, étiquette, favoris), détail de l'entrée choisie, et toutes les actions
(nouveau, modifier, dupliquer, renommer, supprimer, favori, étiquettes, import et export CSV). Chaque action refusée est grisée et dit pourquoi."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget, QDialog, QCheckBox)

from yacm_engine import recherche_palette as rech
from yacm_engine import teintes
from yacm_engine.i18n import N_, tr
from ..confirmations import confirmer

from ..liste_degrades import ROLE_ID, ModeleDegrades
from ..widgets_peinture import swatch_pixmap
from . import nom_pris
from .degrade import GradientDialog

ORIGINES = (("", N_("Toutes les origines")), ("DATA", N_("Du pack")), ("USERDATA", N_("Les miens")), ("FICHIER", N_("Du fichier ouvert")))
ACTIONS = (("nouveau", N_("Nouveau…")), ("modifier", N_("Modifier…")), ("dupliquer", N_("Dupliquer")), ("renommer", N_("Renommer…")), ("supprimer", N_("Supprimer…")))


class BibliothequeDegrades(QWidget):
    """La bibliothèque de dégradés. `choisi(id)` : double-clic ou « Utiliser ce dégradé » (mode choix de la fenêtre)."""

    choisi = Signal(str)

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        lay = QVBoxLayout(self)
        lay.addLayout(self._filtres())
        self.modele = ModeleDegrades(data, self, taille=(120, 40))
        self.liste = QListView()
        self.liste.setModel(self.modele)
        self.liste.setViewMode(QListView.IconMode)
        self.liste.setResizeMode(QListView.Adjust)
        self.liste.setMovement(QListView.Static)
        self.liste.setUniformItemSizes(True)
        self.liste.setWordWrap(True)
        self.liste.setIconSize(QSize(120, 40))
        self.liste.setGridSize(QSize(136, 78))
        self.liste.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.liste.setMinimumSize(460, 260)
        self.liste.doubleClicked.connect(lambda i: self.choisi.emit(self.modele.data(i, ROLE_ID)))
        lay.addWidget(self.liste, 1)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        self.detail.setTextFormat(Qt.PlainText)
        lay.addWidget(self.detail)
        self.raison = QLabel()
        self.raison.setObjectName("muted")
        self.raison.setWordWrap(True)
        lay.addWidget(self.raison)
        self.boutons: dict[str, QPushButton] = {}
        lay.addLayout(self._rangee_actions())
        self.liste.selectionModel().selectionChanged.connect(lambda *_: self._etat())
        self.liste.selectionModel().currentChanged.connect(lambda *_: self._etat())
        self.remplir()

    # ------------------------------------------------------------------ construction
    def _filtres(self) -> QHBoxLayout:
        rang = QHBoxLayout()
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText(tr("Rechercher (nom, groupe, étiquette)…"))
        self.recherche.setClearButtonEnabled(True)
        self.c_origine, self.c_groupe, self.c_etiquette, self.c_teinte = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        self.c_teinte.addItem(tr("Toutes les teintes"), "")
        for cle, texte in teintes.FAMILLES:
            self.c_teinte.addItem(tr(texte), cle)
        self._familles: dict[str, tuple] = {}                   # identifiant -> (repères, famille) : calculée une fois par dégradé
        for cle, texte in ORIGINES:
            self.c_origine.addItem(tr(texte), cle)
        self.chk_favoris = QCheckBox(tr("★ Favoris"))
        for w in (self.recherche, self.c_origine, self.c_groupe, self.c_etiquette, self.c_teinte, self.chk_favoris):
            rang.addWidget(w, 1 if w is self.recherche else 0)
        self.recherche.textChanged.connect(self.remplir)
        self.chk_favoris.toggled.connect(self.remplir)
        for c in (self.c_origine, self.c_groupe, self.c_etiquette, self.c_teinte):
            c.currentIndexChanged.connect(self.remplir)
        return rang

    def _rangee_actions(self) -> QVBoxLayout:
        col = QVBoxLayout()
        rang = QHBoxLayout()
        for cle, texte in ACTIONS:
            b = QPushButton(tr(texte))
            b.clicked.connect(lambda _=False, c=cle: self.agir(c))
            rang.addWidget(b)
            self.boutons[cle] = b
        self.b_favori, self.b_etiquettes = QPushButton(tr("★ Favori")), QPushButton(tr("Étiquettes…"))
        self.b_favori.clicked.connect(self._favori)
        self.b_etiquettes.clicked.connect(self._etiquettes)
        rang.addWidget(self.b_favori)
        rang.addWidget(self.b_etiquettes)
        col.addLayout(rang)
        csv = QHBoxLayout()
        self.b_import, self.b_export = QPushButton(tr("Importer un CSV…")), QPushButton(tr("Exporter en CSV…"))
        self.b_import.clicked.connect(self.importer_csv)
        self.b_export.clicked.connect(self.exporter_csv)
        self.b_tout = QPushButton(tr("Tout sélectionner"))
        self.b_tout.clicked.connect(self.liste.selectAll)
        for b in (self.b_tout, self.b_import, self.b_export):
            csv.addWidget(b)
        csv.addStretch()
        col.addLayout(csv)
        return col

    # ------------------------------------------------------------------ contenu
    def _combo(self, combo: QComboBox, premier: str, valeurs: list[tuple[str, str]]) -> None:
        """Remet le contenu d'un filtre à jour en gardant son choix s'il existe encore (sans relancer le filtrage)."""
        garde = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(premier, "")
        for texte, cle in valeurs:
            combo.addItem(texte, cle)
        i = combo.findData(garde)
        combo.setCurrentIndex(max(0, i))
        combo.blockSignals(False)

    def _filtres_dynamiques(self) -> None:
        groupes = sorted({rech.groupe_valide(e.get("groupe")) for e in self.data.degrades.values()} - {""}, key=rech.normaliser)
        self._combo(self.c_groupe, tr("Tous les groupes"), [(g, rech.normaliser(g)) for g in groupes])
        self._combo(self.c_etiquette, tr("Toutes les étiquettes"), [(f"{t} ({n})", rech.normaliser(t)) for t, n in self.data.etiquettes_connues_degrades()])

    def famille(self, ident: str) -> str:
        """Famille de couleur du dégradé (voir `teintes`), recalculée seulement si ses repères ont changé."""
        stops = self.data.degrades[ident].get("stops")
        gardee = self._familles.get(ident)
        if gardee is None or gardee[0] != stops:
            gardee = self._familles[ident] = (stops, teintes.famille_degrade(stops))
        return gardee[1]

    def ids_filtres(self) -> list[str]:
        ids = self.data.chercher_degrades(self.recherche.text())
        origine, groupe, etiquette, teinte = self.c_origine.currentData(), self.c_groupe.currentData(), self.c_etiquette.currentData(), self.c_teinte.currentData()
        fav = set(self.data.favoris_degrades()) if self.chk_favoris.isChecked() else None
        out = []
        for i in ids:
            e = self.data.degrades[i]
            if origine and e.get("_origine") != origine or fav is not None and i not in fav:
                continue
            if groupe and rech.normaliser(e.get("groupe")) != groupe:
                continue
            if etiquette and etiquette not in {rech.normaliser(t) for t in self.data.etiquettes_degrade(i)}:
                continue
            if teinte and self.famille(i) != teinte:
                continue
            out.append(i)
        return out

    def remplir(self, *_):
        """Recharge la grille selon les filtres, en gardant la sélection de ce qui existe encore."""
        gardes = set(self.cibles())
        self._filtres_dynamiques()
        ids = self.ids_filtres()
        self.modele.remplacer([("degrade", i) for i in ids], self.data.favoris_degrades())
        sm = self.liste.selectionModel()
        for k, i in enumerate(ids):
            if i in gardes:
                sm.select(self.modele.index(k), sm.SelectionFlag.Select)
        self._etat()

    def ident(self) -> str | None:
        """L'entrée choisie : la courante si elle est sélectionnée, sinon la première sélectionnée."""
        cibles = self.cibles()
        cur = self.liste.currentIndex()
        courant = self.modele.data(cur, ROLE_ID) if cur.isValid() else None
        return courant if courant in cibles else (cibles[0] if cibles else None)

    def cibles(self) -> list[str]:
        """Les dégradés visés par une action : ceux qui sont sélectionnés (dans l'ordre d'affichage)."""
        rangs = sorted(i.row() for i in self.liste.selectionModel().selectedIndexes())
        return [self.modele.lignes[r][1] for r in rangs if 0 <= r < len(self.modele.lignes)]

    def selectionner(self, ident: str) -> None:
        """Sélectionne un seul dégradé (le montre dans la grille) ; sans effet s'il est filtré."""
        for k, (_, i) in enumerate(self.modele.lignes):
            if i == ident:
                self.liste.setCurrentIndex(self.modele.index(k))
                self.liste.selectionModel().select(self.modele.index(k), self.liste.selectionModel().SelectionFlag.ClearAndSelect)
                return

    # ------------------------------------------------------------------ état et actions
    def _refus(self, cle: str) -> str | None:
        ident = self.ident()
        if cle == "nouveau":
            return self.data.raison_refus("degrades", "nouveau")
        if cle in ("supprimer", "dupliquer"):
            cibles = self.cibles()
            raisons = [self.data.raison_refus("degrades", cle, i) for i in cibles]
            return None if any(r is None for r in raisons) else (raisons[0] if raisons else tr("Choisissez d'abord une entrée."))
        return self.data.raison_refus("degrades", cle, ident) if ident else tr("Choisissez d'abord une entrée.")

    def _etat(self) -> None:
        raison = ""
        for cle, b in self.boutons.items():
            refus = self._refus(cle)
            b.setEnabled(refus is None)
            raison = raison or (refus if (self.cibles() or cle == "nouveau") else "")
        self.raison.setText(raison)
        ident = self.ident()
        for b in (self.b_favori, self.b_etiquettes):
            b.setEnabled(ident is not None)
        self.b_favori.setText(tr("Retirer des favoris") if ident in self.data.favoris_degrades() else tr("★ Favori"))
        self.b_import.setEnabled(self.data.raison_refus("degrades", "nouveau") is None)
        self.detail.setText(self._texte_detail(ident))

    def _texte_detail(self, ident: str | None) -> str:
        e = self.data.degrades.get(ident) if ident else None
        if not e:
            return tr("{n} dégradé(s)", n=len(self.modele.lignes))
        origine = dict(ORIGINES).get(e.get("_origine"), "")
        parts = [str(e.get("nom", ident)), tr(origine) if origine else "", rech.groupe_valide(e.get("groupe")), ", ".join(self.data.etiquettes_degrade(ident))]
        return " · ".join(p for p in parts if p)

    def agir(self, cle: str) -> None:
        getattr(self, f"_{cle}")(self.ident())
        self.remplir()

    def _nouveau(self, _ident) -> None:
        vide = {"type": "degrade", "nom": tr("Mon dégradé"), "stops": [{"pos": 0.0, "couleur": "#ffffff"}, {"pos": 1.0, "couleur": "#808080"}]}
        dlg = GradientDialog(self.data, vide, self, mode="nouveau")
        dlg.exec()

    def _modifier(self, ident) -> None:
        GradientDialog(self.data, self.data.peinture_degrade(ident), self, mode="bibliotheque", cible_id=ident).exec()

    def _dupliquer(self, _ident) -> None:
        for i in self.cibles():
            if self.data.raison_refus("degrades", "dupliquer", i) is None:
                self.data.dupliquer_entree("degrades", i)

    def _renommer(self, ident) -> None:
        nom, ok = QInputDialog.getText(self, tr("Renommer"), tr("Nom :"), text=self.data.degrades[ident].get("nom", ""))
        if ok and nom.strip():
            nom_pris.enregistrer(self, self.data, nom.strip(), lambda n, remp: self.data.renommer_degrade(ident, n, remp))

    def _supprimer(self, _ident) -> None:
        sup = [i for i in self.cibles() if self.data.raison_refus("degrades", "supprimer", i) is None]
        qui = self.data.degrades[sup[0]].get("nom", sup[0]) if len(sup) == 1 else tr("{k} entrées", k=len(sup))
        if sup and confirmer(self, tr("Supprimer"), tr("Supprimer « {n} » de vos entrées ? Les cartes qui l'utilisent ne changent pas.", n=qui)):
            self.data.supprimer_entrees("degrades", sup)

    def _favori(self) -> None:
        for i in self.cibles() or ([self.ident()] if self.ident() else []):
            self.data.basculer_favori_degrade(i)
        self.remplir()

    def _etiquettes(self) -> None:
        ident = self.ident()
        if not ident:
            return
        texte, ok = QInputDialog.getText(self, tr("Étiquettes du dégradé"), tr("Étiquettes, séparées par des virgules :"), text=", ".join(self.data.etiquettes_perso_degrade(ident)))
        if ok:
            self.data.definir_etiquettes_degrade(ident, texte.split(","))
            self.remplir()

    # ------------------------------------------------------------------ import / export CSV
    def importer_csv(self) -> None:
        chemin, _ = QFileDialog.getOpenFileName(self, tr("Importer des dégradés"), "", tr("Fichiers CSV (*.csv);;Tous les fichiers (*)"))
        if not chemin:
            return
        try:
            lus, erreurs = self.data.lire_degrades_csv(chemin)
        except (OSError, ValueError) as exc:                   # fichier illisible, trop gros ou aux cases démesurées
            QMessageBox.warning(self, tr("Importer des dégradés"), str(exc))
            return
        choisis, conflit = lus, "renommer"
        if lus:
            dlg = ImportDegradesDialog(lus, erreurs, self)
            if not dlg.exec():
                return
            choisis, conflit = dlg.choisis(), dlg.conflit()
        r = self.data.importer_degrades(choisis, conflit)
        self.remplir()
        texte = tr("{a} dégradé(s) ajouté(s), {i} déjà présent(s).", a=r["ajoutes"], i=r["ignores"])
        if r.get("remplaces"):
            texte += " " + tr("{r} remplacé(s).", r=r["remplaces"])
        if erreurs and not lus:
            texte += "\n\n" + tr("Lignes ignorées :") + "\n" + "\n".join(erreurs[:15])
        QMessageBox.information(self, tr("Importer des dégradés"), texte)

    def exporter_csv(self) -> None:
        """Exporte les dégradés sélectionnés ; sans sélection, demande si c'est « les miens » ou « tous »."""
        coches = self.cibles() or None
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
    """Choix des dégradés à importer depuis un CSV : une case par dégradé (ceux qui sont déjà à vous sont décochés), aperçu, lignes invalides signalées,
    et ce qu'on fait des noms déjà pris (pour tous les dégradés importés)."""

    def __init__(self, lus: list[dict], erreurs: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Importer des dégradés"))
        self.setMinimumSize(460, 480)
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
        rang.addWidget(QLabel(tr("Si un nom existe déjà :")))
        self.c_conflit = QComboBox()
        for cle, texte in (("renommer", tr("ajouter sous un autre nom")), ("remplacer", tr("remplacer le mien")), ("ignorer", tr("ne pas l'importer"))):
            self.c_conflit.addItem(texte, cle)
        rang.addWidget(self.c_conflit)
        rang.addStretch()
        lay.addLayout(rang)
        lay.addLayout(self._boutons())
        self._compte()

    def _boutons(self) -> QHBoxLayout:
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
        return rang

    def _tous(self, oui: bool):
        for i in range(self.liste.count()):
            self.liste.item(i).setCheckState(Qt.Checked if oui else Qt.Unchecked)

    def choisis(self) -> list[dict]:
        return [d for i, d in enumerate(self.lus) if self.liste.item(i).checkState() == Qt.Checked]

    def conflit(self) -> str:
        return self.c_conflit.currentData()

    def _compte(self):
        n = len(self.choisis())
        self.ok.setText(tr("Importer ({n})", n=n))
        self.ok.setEnabled(n > 0)
