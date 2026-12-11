"""Tables de valeurs d'un élément du type : édition et bibliothèque de tables."""
from __future__ import annotations


from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSplitter, QVBoxLayout, QWidget, QTreeWidget, QTreeWidgetItem, QPlainTextEdit, QTableWidget, QTableWidgetItem
from pathlib import Path

from yacm_engine.i18n import tr
from ..editeur_choix import EditeurChoix
from ..liste_choix import ChoixTexteLibre


class TableDialog(QDialog):
    """Éditeur de table en grille : une ligne par valeur du sélecteur (colonne « Clé »), une colonne par valeur à lire, les colonnes ayant un nom.
    Copier-coller depuis un tableur, reprise d'une table du pack. Résultat dans `table` ({colonnes, lignes}) une fois acceptée."""

    def __init__(self, table: dict | None, tables_pack: list | None = None, parent=None):
        super().__init__(parent)
        self.table: dict | None = None
        self.setWindowTitle(tr("Table"))
        self.resize(760, 480)
        lay = QVBoxLayout(self)
        intro = QLabel(tr("Chaque ligne commence par sa clé (la valeur du sélecteur qui la choisit, comparée exactement : « 4 » n'est pas « 4+ »). "
                          "Double-cliquez sur le titre d'une colonne pour la renommer. Vous pouvez coller depuis un tableur."))
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        lay.addWidget(intro)
        self.grille = QTableWidget()
        self.grille.horizontalHeader().sectionDoubleClicked.connect(self._renommer_colonne)
        lay.addWidget(self.grille, 1)
        rang = QHBoxLayout()
        for texte, fn in ((tr("＋ Ligne"), self._ajouter_ligne), (tr("− Ligne"), self._retirer_ligne), (tr("＋ Colonne"), self._ajouter_colonne),
                          (tr("− Colonne"), self._retirer_colonne), (tr("Coller depuis un tableur"), self._coller)):
            b = QPushButton(texte)
            b.clicked.connect(lambda _=False, f=fn: f())
            rang.addWidget(b)
        self.pack_combo = None
        if tables_pack:
            self.tables_pack = tables_pack
            self.pack_combo = QComboBox()
            self.pack_combo.addItem(tr("Reprendre une table du pack…"), None)
            for i, (nom, _t) in enumerate(tables_pack):
                self.pack_combo.addItem(nom, i)
            self.pack_combo.currentIndexChanged.connect(self._reprendre)
            rang.addWidget(self.pack_combo)
        rang.addStretch(1)
        lay.addLayout(rang)
        boutons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        boutons.accepted.connect(self._ok)
        boutons.rejected.connect(self.reject)
        lay.addWidget(boutons)
        self._remplir(table or {"colonnes": ["Valeur"], "lignes": [{"cle": "1", "valeurs": [""]}]})

    def _remplir(self, t: dict):
        cols, lignes = list(t.get("colonnes") or []), list(t.get("lignes") or [])
        self.grille.clear()
        self.grille.setColumnCount(len(cols) + 1)
        self.grille.setRowCount(len(lignes))
        self.grille.setHorizontalHeaderLabels([tr("Clé")] + [str(c) for c in cols])
        for r, l in enumerate(lignes):
            self.grille.setItem(r, 0, QTableWidgetItem(str(l.get("cle", ""))))
            for c in range(len(cols)):
                v = (l.get("valeurs") or [])
                self.grille.setItem(r, c + 1, QTableWidgetItem(str(v[c]) if c < len(v) and v[c] is not None else ""))

    def _lire(self) -> dict:
        n = self.grille.columnCount() - 1
        cols = [self.grille.horizontalHeaderItem(c + 1).text() for c in range(n)]
        lignes = []
        for r in range(self.grille.rowCount()):
            def cell(c):
                it = self.grille.item(r, c)
                return it.text() if it is not None else ""
            lignes.append({"cle": cell(0), "valeurs": [cell(c + 1) for c in range(n)]})
        return {"colonnes": cols, "lignes": lignes}

    def _ajouter_ligne(self):
        self.grille.insertRow(self.grille.rowCount())

    def _retirer_ligne(self):
        r = self.grille.currentRow()
        if r >= 0:
            self.grille.removeRow(r)

    def _ajouter_colonne(self):
        nom, ok = QInputDialog.getText(self, tr("Nouvelle colonne"), tr("Nom de la colonne :"))
        if ok and nom.strip():
            n = self.grille.columnCount()
            self.grille.insertColumn(n)
            self.grille.setHorizontalHeaderItem(n, QTableWidgetItem(nom.strip()))

    def _retirer_colonne(self):
        c = self.grille.currentColumn()
        if c >= 1:
            self.grille.removeColumn(c)

    def _renommer_colonne(self, c: int):
        if c < 1:
            return
        nom, ok = QInputDialog.getText(self, tr("Renommer la colonne"), tr("Nom de la colonne :"), text=self.grille.horizontalHeaderItem(c).text())
        if ok and nom.strip():
            self.grille.horizontalHeaderItem(c).setText(nom.strip())

    def _coller(self):
        texte = QApplication.clipboard().text()
        rangs = [l.split("\t") for l in texte.splitlines() if l.strip()]
        if not rangs:
            QMessageBox.information(self, tr("Table"), tr("Le presse-papiers est vide : copiez d'abord des cellules depuis votre tableur."))
            return
        n = max(len(r) for r in rangs) - 1
        if n < 1:
            QMessageBox.information(self, tr("Table"), tr("Il faut au moins deux colonnes collées : la clé, puis une valeur."))
            return
        entete = QMessageBox.question(self, tr("Coller"), tr("La première ligne collée contient-elle les noms des colonnes ?"),
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes) == QMessageBox.Yes
        cols = [c.strip() for c in rangs[0][1:]] if entete else [str(i + 1) for i in range(n)]
        cols += [str(len(cols) + i + 1) for i in range(n - len(cols))]
        corps = rangs[1:] if entete else rangs
        self._remplir({"colonnes": cols, "lignes": [{"cle": r[0], "valeurs": r[1:]} for r in corps]})

    def _reprendre(self, _i):
        k = self.pack_combo.currentData()
        if k is not None:
            self._remplir(self.tables_pack[k][1])
            self.pack_combo.setCurrentIndex(0)

    def _ok(self):
        from yacm_engine import recettes as rc
        try:
            self.table = rc.normaliser_table(self._lire())
        except ValueError as exc:
            QMessageBox.warning(self, tr("Table"), str(exc)[0].upper() + str(exc)[1:] + ".")
            return
        self.accept()


class BibliothequeDialog(QDialog):
    """Bibliothèque d'éléments de l'éditeur de type : familles et recettes à gauche, description et questions à droite.
    Résultat : `recette` (identifiant) et `reponses` (dict) une fois acceptée."""

    def __init__(self, recettes: dict, parent=None, contexte: dict | None = None, data=None):
        super().__init__(parent)
        self.recettes, self._data = recettes, data          # `data` : l'espace de travail, pour la bibliothèque d'images
        self.contexte = contexte or {}                  # {"selecteurs": [(id, nom)], "tables": [(nom, table)]}
        self._tables: dict[str, dict] = {}
        self.recette: str | None = None
        self.reponses: dict = {}
        self._champs: dict = {}
        self.setWindowTitle(tr("Ajouter un élément au type"))
        self.resize(760, 480)
        lay = QVBoxLayout(self)
        split = QSplitter()
        split.setChildrenCollapsible(False)
        self.arbre = QTreeWidget()
        self.arbre.setHeaderHidden(True)
        familles: dict[str, QTreeWidgetItem] = {}
        for rid, r in recettes.items():
            fam = r.get("famille", "")
            if fam not in familles:
                familles[fam] = QTreeWidgetItem(self.arbre, [tr(fam)])
                familles[fam].setFlags(Qt.ItemIsEnabled)
            it = QTreeWidgetItem(familles[fam], [tr(r.get("nom", rid))])
            it.setData(0, Qt.UserRole, rid)
        self.arbre.expandAll()
        self.arbre.currentItemChanged.connect(self._choisir)
        split.addWidget(self.arbre)
        droite = QWidget()
        self.col = QVBoxLayout(droite)
        self.desc = QLabel("")
        self.desc.setWordWrap(True)
        self.desc.setObjectName("muted")
        self.col.addWidget(self.desc)
        self.form = QVBoxLayout()
        self.col.addLayout(self.form)
        self.col.addStretch(1)
        split.addWidget(droite)
        split.setSizes([240, 520])
        lay.addWidget(split, 1)
        boutons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.b_ok = boutons.button(QDialogButtonBox.Ok)
        self.b_ok.setText(tr("Ajouter"))
        boutons.accepted.connect(self._valider)
        boutons.rejected.connect(self.reject)
        lay.addWidget(boutons)
        self.b_ok.setEnabled(False)

    def _vider(self):
        while self.form.count():
            it = self.form.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._champs = {}

    def _choisir(self, courant, _prec=None):
        rid = courant.data(0, Qt.UserRole) if courant is not None else None
        self._vider()
        self.recette = rid
        self.b_ok.setEnabled(rid is not None)
        if rid is None:
            self.desc.setText(tr("Choisissez un élément dans la liste."))
            return
        r = self.recettes[rid]
        self.desc.setText(tr(r.get("description", "")))
        for q in r.get("questions", []):
            self._poser_question(q)

    def _poser_question(self, q: dict) -> None:
        """Pose une question de la recette : son intitulé puis le champ qui convient à son type (`_q_<type>`)."""
        genre = q.get("type", "texte")
        if genre == "autre":                                # la case porte son propre intitulé
            w = ChoixTexteLibre(None, self, image=q.get("genre") == "image")
            self.form.addWidget(w)
            self._champs[q["cle"]] = ("autre", w)
            return
        lib = QLabel(tr(q.get("libelle", q["cle"])))
        lib.setWordWrap(True)
        self.form.addWidget(lib)
        if genre in ("lignes", "images") and q.get("sortie") in ("options_texte", "options_image"):
            genre = "liste"                                 # une liste de choix : le même éditeur que dans les réglages ⚙
        self._champs[q["cle"]] = (genre, getattr(self, f"_q_{genre}")(q))

    @staticmethod
    def _defaut(q: dict) -> str:
        """Valeur de départ d'une question de texte (traduite : les recettes du moteur sont en français)."""
        return tr(q.get("defaut", ""))

    def _q_texte(self, q: dict):
        w = QLineEdit(self._defaut(q))
        self.form.addWidget(w)
        return w

    def _q_lignes(self, q: dict):
        w = QPlainTextEdit(self._defaut(q))
        w.setMaximumHeight(110)
        self.form.addWidget(w)
        return w

    def _q_liste(self, q: dict):
        if q.get("type") == "images":
            w = EditeurChoix("image", [], minimum=0, data=self._data)
        else:
            lignes = [x.strip() for x in self._defaut(q).splitlines() if x.strip()]
            w = EditeurChoix("texte", [{"libelle": x, "texte": x} for x in lignes], minimum=1)
        self.form.addWidget(w)
        return w

    def _q_image(self, q: dict):
        ligne = QHBoxLayout()
        w = QLineEdit()
        w.setPlaceholderText(tr("(aucun fichier)"))
        b = QPushButton(tr("Parcourir…"))
        b.clicked.connect(lambda _=False, w=w: self._parcourir(w))
        ligne.addWidget(w, 1)
        ligne.addWidget(b)
        cadre = QWidget()
        cadre.setLayout(ligne)
        ligne.setContentsMargins(0, 0, 0, 0)
        self.form.addWidget(cadre)
        return w

    def _q_table(self, q: dict):
        resume = QLabel(tr("(aucune table)"))
        b = QPushButton(tr("Modifier la table…"))
        b.clicked.connect(lambda _=False, c=q["cle"], r=resume: self._editer_table(c, r))
        self.form.addWidget(resume)
        self.form.addWidget(b)
        return resume

    def _q_element(self, q: dict):
        w = QComboBox()
        for iid, nom in self.contexte.get("selecteurs", []):
            w.addItem(nom, iid)
        self.form.addWidget(w)
        return w

    def _q_colonne(self, q: dict):
        w = QComboBox()
        self.form.addWidget(w)
        return w

    def _q_choix(self, q: dict):
        w = QComboBox()
        for valeur, libelle in q.get("options", []):
            w.addItem(tr(libelle), valeur)
        w.setCurrentIndex(max(0, w.findData(q.get("defaut"))))
        self.form.addWidget(w)
        return w

    def _q_collection(self, q: dict):
        w = QComboBox()
        for cid, nom in self.contexte.get("collections", []):
            w.addItem(nom, cid)
        if not w.count():
            self.form.addWidget(QLabel(tr("Ce pack ne déclare aucune collection (dossier « collections » du pack).")))
        self.form.addWidget(w)
        return w

    def _q_images(self, q: dict):
        return self._champ_images()

    def _champ_images(self):
        """Question `images` : liste d'images (nom affiché modifiable au double-clic), boutons Ajouter / Retirer."""
        w = QListWidget()
        w.setMaximumHeight(190)
        w.setIconSize(QSize(40, 40))
        self.form.addWidget(QLabel(tr("Double-cliquez sur un nom pour le changer (c'est le nom affiché dans la liste de choix).")))
        b = QPushButton(tr("Ajouter des images…"))
        b.clicked.connect(lambda _=False, w=w: self._ajouter_images(w))
        b2 = QPushButton(tr("Retirer la sélection"))
        b2.clicked.connect(lambda _=False, w=w: [w.takeItem(w.row(i)) for i in w.selectedItems()])
        self.form.addWidget(w)
        lg = QHBoxLayout()
        lg.addWidget(b)
        lg.addWidget(b2)
        cadre = QWidget()
        cadre.setLayout(lg)
        lg.setContentsMargins(0, 0, 0, 0)
        self.form.addWidget(cadre)
        return w

    def _editer_table(self, cle, resume):
        dlg = TableDialog(self._tables.get(cle), self.contexte.get("tables"), self)
        if dlg.exec() == QDialog.Accepted and dlg.table:
            self._tables[cle] = dlg.table
            resume.setText(tr("{n} ligne(s) × {m} colonne(s)", n=len(dlg.table["lignes"]), m=len(dlg.table["colonnes"])))
            for g, w in self._champs.values():
                if g == "colonne":
                    w.clear()
                    w.addItems(dlg.table["colonnes"])

    def _parcourir(self, champ):
        from .bibliotheque_styles import choisir_images
        fs = choisir_images(self._data, self, tr("Choisir une image"))
        if fs:
            champ.setText(fs[0])

    def _ajouter_images(self, liste):
        from .bibliotheque_styles import choisir_images
        for f in choisir_images(self._data, self, tr("Choisir des images"), multiple=True):
            it = QListWidgetItem(Path(f).stem)                       # le nom affiché dans la liste de choix : modifiable (double-clic)
            it.setData(Qt.UserRole, f)
            it.setToolTip(f)
            pm = QPixmap(f)
            if not pm.isNull():
                it.setIcon(QIcon(pm.scaled(40, 40, Qt.KeepAspectRatio, Qt.SmoothTransformation)))          # aperçu en face du nom
            it.setFlags(it.flags() | Qt.ItemIsEditable)
            liste.addItem(it)

    def _valider(self):
        rep = {}
        for cle, (genre, w) in self._champs.items():
            if genre in ("texte", "image"):
                rep[cle] = w.text()
            elif genre == "lignes":
                rep[cle] = w.toPlainText()
            elif genre == "table":
                rep[cle] = self._tables.get(cle)
            elif genre == "autre":
                rep[cle] = w.nom()
            elif genre == "liste":
                rep[cle] = w.reponse_creation()
            elif genre in ("element", "choix", "collection"):
                rep[cle] = w.currentData()
            elif genre == "colonne":
                rep[cle] = w.currentText()
            else:                                                  # images : le fichier et le nom affiché (modifiable dans la liste)
                rep[cle] = [{"fichier": w.item(i).data(Qt.UserRole), "nom": w.item(i).text()} for i in range(w.count())]
        self.reponses = rep
        self.accept()
