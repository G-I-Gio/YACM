"""Fenêtre de réglage (engrenage) d'un élément du type personnel."""
from __future__ import annotations


from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout, QWidget, QGridLayout, QToolButton, QScrollArea

from yacm_engine.i18n import N_, tr

from ..liste_choix import ListeChoixMixin
from .blocs_dialog import BlocsDialog
from .table_dialog import TableDialog


class ElementDialog(ListeChoixMixin, QDialog):
    """Réglages d'un élément du type (l'engrenage) : nom, ce qui reste modifiable sur les cartes (le reste est définitif), verrou de calque, suppression.
    Résultat dans `reglages` ({nom, fixe, verrou}) ; `supprimer` est vrai si l'on a demandé le retrait de l'élément."""

    LIBELLES = (("contenu", N_("Texte (onglet Contenu)")), ("style", N_("Style : couleurs, polices, tailles (onglet Style)")), ("calque", N_("Position et taille (onglet Calques)")))

    def __init__(self, info: dict, parent=None, tables_pack: list | None = None, data=None):
        super().__init__(parent)
        self._data = data
        self.supprimer = False
        self.vers_style = False
        self.reglages: dict = {}
        self._info, self._tables_pack, self._table, self._blocs = info, tables_pack, None, None
        self.setWindowTitle(tr("Réglages de l'élément"))
        self.resize(600, 720)
        lay = QVBoxLayout(self)
        self._section_nom(lay, info)
        self._section_blocs(lay, info)
        self._section_table(lay, info)                  # ce qui est propre à l'élément (table, liste de choix) d'abord, les réglages généraux ensuite
        self._section_liste(lay, info)
        self._section_categories(lay, info)
        self._section_emplacement(lay, info)
        self._section_ordre_champs(lay, info)
        self._section_libelles(lay, info)
        self._section_boutons(lay, info)

    def _section_nom(self, lay, info) -> None:
        """Nom de l'élément."""
        lay.addWidget(QLabel(tr("Nom de l'élément (dans les listes et les calques) :")))
        self.nom = QLineEdit(info["nom"])
        lay.addWidget(self.nom)

    def _section_categories(self, lay, info) -> None:
        """Ce qui reste modifiable sur les cartes (le reste est définitif)."""
        lay.addWidget(QLabel(tr("Modifiable sur les cartes (décoché = définitif : seul l'éditeur de type peut le changer) :")))
        self.cases: dict[str, QCheckBox] = {}
        for cle, lib in self.LIBELLES:
            c = QCheckBox(tr(lib))
            dispo = cle in info["categories"]
            c.setEnabled(dispo)
            c.setChecked(dispo and cle not in info["fixe"])
            if not dispo:
                c.setToolTip(tr("Cet élément n'a rien de ce genre à régler"))
            self.cases[cle] = c
            lay.addWidget(c)
        note = QLabel(tr("Ces choix valent pour toutes les variantes du type. Les valeurs, positions et états par défaut sont, eux, ceux de la variante en cours d'édition."))
        note.setWordWrap(True)
        note.setObjectName("muted")
        lay.addWidget(note)

    def _section_emplacement(self, lay, info) -> None:
        """Où apparaît la case « afficher », verrou de calque, affichage par défaut."""
        self.emplacement = QComboBox()
        self.emplacement.addItem(tr("Contenu"), "contenu")
        self.emplacement.addItem(tr("Style"), "style")
        self.emplacement.setCurrentIndex(0 if info.get("emplacement_actif") == "contenu" else 1)
        self.l_emplacement = QLabel(tr("La case qui affiche ou masque cet élément apparaît dans l'onglet :"))
        for w in (self.l_emplacement, self.emplacement):
            w.setVisible(bool(info.get("case_actif")))
            lay.addWidget(w)
        self.verrou = QCheckBox(tr("Calque verrouillé par défaut (toutes les variantes)"))
        self.verrou.setChecked(info["verrou"])
        self.verrou.setEnabled("calque" in info["categories"])
        lay.addWidget(self.verrou)
        lay.addWidget(QLabel(tr("Affichage par défaut sur une carte (toutes les variantes) :")))
        self.etat = QComboBox()
        for v, lib in (("oui", tr("Toujours affiché")), ("option", tr("Optionnel (une case à cocher le montre ou le masque)")), ("non", tr("Absent (jamais affiché)"))):
            if v != "option" or info.get("case_actif") or info.get("etat") == "option":          # sans case à cocher possible, « optionnel » n'a pas de sens
                self.etat.addItem(lib, v)
        self.etat.setCurrentIndex(max(0, self.etat.findData(info.get("etat", "oui"))))
        lay.addWidget(self.etat)

    def _section_blocs(self, lay, info) -> None:
        """Conteneur de blocs : ses modèles de blocs et ses réglages se décrivent dans une fenêtre à part."""
        if not info.get("blocs"):
            return
        lay.addWidget(QLabel(tr("Blocs répétables : l'utilisateur de la carte en ajoute selon ces modèles.")))
        b = QPushButton(tr("Modèles de blocs…"))
        b.clicked.connect(self._modifier_blocs)
        lay.addWidget(b)

    def _modifier_blocs(self):
        dlg = BlocsDialog(self._info["blocs"] if self._blocs is None else {**self._info["blocs"], **self._blocs}, self, self._data)
        if dlg.exec() == QDialog.Accepted and dlg.resultat:
            self._blocs = dlg.resultat

    def _section_table(self, lay, info) -> None:
        """L'élément lit une table : sélecteur, table, colonne lue, saisie."""
        self.saisie = self.colonne = self.l_table = self.selecteur = None
        if info.get("table"):                                   # l'élément lit une table : la table, la colonne lue, la saisie du sélecteur
            t = info["table"]
            lay.addWidget(QLabel(tr("Élément dont la valeur choisit la ligne de la table (le sélecteur) :")))
            self.selecteur = QComboBox()
            for i, nom in t.get("candidats", []):
                self.selecteur.addItem(nom, i)
            self.selecteur.setCurrentIndex(max(0, self.selecteur.findData(t.get("selecteur_id"))))
            lay.addWidget(self.selecteur)
            lay.addWidget(QLabel(tr("Table :")))
            self.l_table = QLabel(tr("{n} ligne(s) × {m} colonne(s)", n=len(t["table"].get("lignes", [])), m=len(t["table"].get("colonnes", []))))
            b_tab = QPushButton(tr("Modifier la table…"))
            b_tab.clicked.connect(self._modifier_table)
            lig = QHBoxLayout()
            lig.addWidget(self.l_table, 1)
            lig.addWidget(b_tab)
            lay.addLayout(lig)
            b_style = QPushButton(tr("Mise en forme (couleur, police, taille…)…"))
            b_style.setToolTip(tr("Enregistre les réglages puis ouvre l'onglet Style de cet élément"))
            b_style.clicked.connect(self._vers_style)
            lay.addWidget(b_style)
            if t["colonne"]:
                lay.addWidget(QLabel(tr("Colonne affichée :")))
                self.colonne = QComboBox()
                self.colonne.addItems(t["table"].get("colonnes", []))
                self.colonne.setCurrentText(t["colonne"])
                lay.addWidget(self.colonne)
            lay.addWidget(QLabel(tr("Saisie de la valeur du sélecteur :")))
            self.saisie = QComboBox()
            for v, lib in (("libre", tr("On tape la valeur")), ("liste", tr("Liste déroulante des clés de la table")), ("numerique", tr("Sélecteur numérique (flèches)"))):
                self.saisie.addItem(lib, v)
            self.saisie.setCurrentIndex(max(0, self.saisie.findData(t["saisie"])))
            lay.addWidget(self.saisie)

    def _section_ordre_champs(self, lay, info) -> None:
        """Ordre des champs de l'élément dans l'onglet Contenu."""
        self.liste_champs = None
        champs_c = [l for l in info.get("libelles", []) if l["onglet"] == "contenu"]
        ordre0 = [c for c in info.get("ordre_champs", []) if c in {l["cle"] for l in champs_c}]
        if len(ordre0) >= 2:                                     # ordre des champs de cet élément dans l'onglet Contenu
            lay.addWidget(QLabel(tr("Ordre des champs dans l'onglet Contenu :")))
            ligne = QHBoxLayout()
            self.liste_champs = QListWidget()
            self.liste_champs.setMaximumHeight(26 * min(len(ordre0), 5) + 8)
            noms = {l["cle"]: l["actuel"] for l in champs_c}
            for c in ordre0:
                it = QListWidgetItem(noms.get(c, c))
                it.setData(Qt.UserRole, c)
                self.liste_champs.addItem(it)
            self.liste_champs.setCurrentRow(0)
            self._ordre_champs0 = list(ordre0)
            ligne.addWidget(self.liste_champs, 1)
            col = QVBoxLayout()
            for sym, tip, d in (("▲", tr("Monter ce champ"), -1), ("▼", tr("Descendre ce champ"), 1)):
                b = QToolButton()
                b.setText(sym)
                b.setToolTip(tip)
                b.clicked.connect(lambda _=False, d=d: self._bouger_champ(d))
                col.addWidget(b)
            col.addStretch(1)
            ligne.addLayout(col)
            lay.addLayout(ligne)

    def _section_libelles(self, lay, info) -> None:
        """Textes affichés des champs (le texte d'origine revient si on les vide)."""
        self.libelles: dict[str, tuple[QLineEdit, str]] = {}
        if info.get("libelles"):
            lay.addWidget(QLabel(tr("Textes affichés (laissez vide pour le texte d'origine) :")))
            zone = QScrollArea()
            zone.setWidgetResizable(True)
            fond = QWidget()
            grille = QGridLayout(fond)
            for r, l in enumerate(info["libelles"]):
                grille.addWidget(QLabel(tr("{o} · {g}", o=tr("Contenu") if l["onglet"] == "contenu" else tr("Style"), g=tr(l["genre"]))), r, 0)
                champ = QLineEdit(l["actuel"])
                champ.setPlaceholderText(l["defaut"])
                grille.addWidget(champ, r, 1)
                self.libelles[l["cle"]] = (champ, l["actuel"])
            grille.setColumnStretch(1, 1)
            zone.setWidget(fond)
            lay.addWidget(zone, 1)
        else:
            lay.addStretch(1)

    def _section_boutons(self, lay, info) -> None:
        """Supprimer, valider, annuler."""
        bas = QHBoxLayout()
        b_sup = QPushButton(tr("Supprimer cet élément…"))
        b_sup.clicked.connect(self._supprimer)
        bas.addWidget(b_sup)
        bas.addStretch(1)
        boutons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        boutons.accepted.connect(self._ok)
        boutons.rejected.connect(self.reject)
        bas.addWidget(boutons)
        lay.addLayout(bas)

    def _bouger_champ(self, d: int):
        r = self.liste_champs.currentRow()
        if 0 <= r + d < self.liste_champs.count():
            it = self.liste_champs.takeItem(r)
            self.liste_champs.insertItem(r + d, it)
            self.liste_champs.setCurrentRow(r + d)

    def _supprimer(self):
        self.supprimer = True
        self.accept()

    def _vers_style(self):
        self.vers_style = True
        self._ok()
        if not self.result():
            self.vers_style = False

    def _modifier_table(self):
        t = self._table or self._info["table"]["table"]
        dlg = TableDialog(t, self._tables_pack, self)
        if dlg.exec() == QDialog.Accepted and dlg.table:
            self._table = dlg.table
            self.l_table.setText(tr("{n} ligne(s) × {m} colonne(s)", n=len(dlg.table["lignes"]), m=len(dlg.table["colonnes"])))
            if self.colonne is not None:
                courant = self.colonne.currentText()
                self.colonne.clear()
                self.colonne.addItems(dlg.table["colonnes"])
                if courant in dlg.table["colonnes"]:
                    self.colonne.setCurrentText(courant)

    def _reglages_propres(self) -> None:
        """Ce que l'élément a de propre : sa table, ses modèles de blocs."""
        if self._table is not None:
            self.reglages["table"] = self._table
        if self._blocs is not None:
            self.reglages["blocs"] = self._blocs

    def _ok(self):
        if not self.nom.text().strip():
            QMessageBox.warning(self, tr("Réglages de l'élément"), tr("Le nom est obligatoire."))
            return
        self.reglages = {"nom": self.nom.text().strip(), "fixe": [k for k, c in self.cases.items() if c.isEnabled() and not c.isChecked()],
                         "verrou": self.verrou.isChecked()}
        self._reglages_propres()
        if self.selecteur is not None and self.selecteur.currentData() not in (None, self._info["table"].get("selecteur_id")):
            self.reglages["selecteur"] = self.selecteur.currentData()
        if self.colonne is not None and self.colonne.currentText() != self._info["table"]["colonne"]:
            self.reglages["colonne"] = self.colonne.currentText()
        if self.saisie is not None and self.saisie.currentData() != self._info["table"]["saisie"]:
            self.reglages["saisie"] = self.saisie.currentData()
        if not self._lire_choix():
            return
        modifies = {cle: champ.text().strip() for cle, (champ, avant) in self.libelles.items() if champ.text().strip() != avant}
        if modifies:
            self.reglages["libelles"] = modifies
        if self.liste_champs is not None:
            ordre = [self.liste_champs.item(r).data(Qt.UserRole) for r in range(self.liste_champs.count())]
            if ordre != self._ordre_champs0:
                self.reglages["ordre_champs"] = ordre
        if self.etat.currentData() != self._info.get("etat", "oui"):
            self.reglages["etat"] = self.etat.currentData()
        if self.emplacement.isVisibleTo(self):
            self.reglages["emplacement_actif"] = self.emplacement.currentData()
        self.accept()
