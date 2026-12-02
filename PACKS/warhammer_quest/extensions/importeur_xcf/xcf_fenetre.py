"""Fenêtre d'import : liste de fichiers XCF, lecture, aperçu du rendu YACM, choix des cartes à créer."""
from __future__ import annotations

import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QApplication, QAbstractItemView, QHeaderView, QMessageBox, QComboBox, QProgressDialog)

from yacm_engine.i18n import tr
import xcf_conversion as conversion
import xcf_extraction as extraction
import xcf_lecture as lecture

COL_FICHIER, COL_GABARIT, COL_TITRE, COL_ILLUS, COL_JETS, COL_REMARQUES = range(6)
CHOIX_JETS = [("importe", "Conserver l'importé"), ("calcule", "Utiliser le calculé")]


def cle_naturelle(chemin) -> list:
    """Tri « naturel » : 1-1, 1-2, 2-1, …, 10-1 (et non 1-1, 1-2, 10-1, 11-1, 2-1)."""
    import re
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", Path(chemin).name)]


class FenetreImport(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent or ctx.fenetre)
        self.ctx, self.ws = ctx, ctx.ws
        self.entrees: list[dict] = []          # {"chemin", "extrait" | None, "erreur"}
        self.crees: list[Path] = []
        self.setWindowTitle(tr("Importer des cartes GIMP (XCF)"))
        self.resize(1100, 680)
        lay = QVBoxLayout(self)
        haut = QHBoxLayout()
        b_add = QPushButton(tr("Ajouter des fichiers XCF…"))
        b_dir = QPushButton(tr("Ajouter un dossier…"))
        b_del = QPushButton(tr("Retirer la sélection"))
        for b in (b_add, b_dir, b_del):
            haut.addWidget(b)
        haut.addStretch(1)
        lay.addLayout(haut)
        corps = QHBoxLayout()
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([tr("Fichier"), tr("Gabarit"), tr("Titre"), tr("Illustrations"), tr("Jets pour toucher"), tr("Remarques")])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(COL_REMARQUES, QHeaderView.Stretch)
        corps.addWidget(self.table, 3)
        droite = QVBoxLayout()
        self.apercu = QLabel(tr("Ajoutez des fichiers .xcf pour voir un aperçu."))
        self.apercu.setAlignment(Qt.AlignCenter)
        self.apercu.setMinimumSize(390, 585)
        self.apercu.setWordWrap(True)
        droite.addWidget(self.apercu, 1)
        corps.addLayout(droite, 2)
        lay.addLayout(corps, 1)
        self.cb_contour = QCheckBox(tr("Le texte contourne les illustrations (contour)"))
        self.cb_contour.setChecked(True)
        lay.addWidget(self.cb_contour)
        self.cb_numeros = QCheckBox(tr("Une carte par numéro du nom de fichier (« 12-65.xcf » crée les cartes 12 et 65)"))
        self.cb_numeros.setChecked(True)
        lay.addWidget(self.cb_numeros)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        bas = QHBoxLayout()
        bas.addStretch(1)
        self.b_import = QPushButton(tr("Importer"))
        self.b_import.setEnabled(False)
        b_fermer = QPushButton(tr("Fermer"))
        bas.addWidget(self.b_import)
        bas.addWidget(b_fermer)
        lay.addLayout(bas)
        b_add.clicked.connect(self.ajouter_fichiers)
        b_dir.clicked.connect(self.ajouter_dossier)
        b_del.clicked.connect(self.retirer)
        self.b_import.clicked.connect(self.importer)
        b_fermer.clicked.connect(self.reject)
        self.table.itemSelectionChanged.connect(self.afficher_apercu)
        self.table.itemChanged.connect(self._item_modifie)

    # ------------------------------------------------------------------ lecture
    def _progression(self, texte: str, total: int) -> QProgressDialog:
        pd = QProgressDialog(texte, tr("Annuler"), 0, max(1, total), self)
        pd.setWindowTitle(tr("Importeur XCF"))
        pd.setWindowModality(Qt.WindowModal)
        pd.setMinimumDuration(0)
        pd.setValue(0)
        QApplication.processEvents()
        return pd

    @staticmethod
    def _lire_un(ch: Path, jets) -> dict:
        """Lecture et extraction d'un fichier (sans Qt : s'exécute dans un fil de travail)."""
        e = {"chemin": ch, "extrait": None, "erreur": ""}
        try:
            doc = lecture.lire(ch)
            profil, score = extraction.reconnaitre(doc)
            if profil is None:
                e["erreur"] = tr("Gabarit non reconnu (pris en charge : Événements, Trésors, Équipements, Monstres, Bestiaire, Sorts, Pièces de donjon).")
            else:
                e["extrait"] = extraction.extraire(doc, profil, jets)
        except (lecture.XcfError, ValueError) as exc:
            e["erreur"] = str(exc)
        except Exception as exc:                      # lecteur : jamais de plantage sur un fichier inattendu
            e["erreur"] = f"Lecture impossible ({type(exc).__name__} : {exc})"
        return e

    def ajouter(self, chemins):
        """Lit les fichiers un à un dans un fil de travail : la fenêtre reste vivante, la barre avance, « Annuler » garde ce qui est déjà lu."""
        deja = {e["chemin"] for e in self.entrees}
        nouveaux = []
        for ch in sorted(map(Path, chemins), key=cle_naturelle):
            if ch not in deja:
                nouveaux.append(ch)
                deja.add(ch)
        if not nouveaux:
            return
        jets = self._jets()
        deja = conversion.cartes_importees(self.ws)                  # fichiers déjà importés dans le deck ouvert
        pd = self._progression(tr("Lecture des fichiers XCF…"), len(nouveaux))
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                for k, ch in enumerate(nouveaux):
                    pd.setLabelText(tr("Lecture de {f}  ({k}/{n})", f=ch.name, k=k + 1, n=len(nouveaux)))
                    fut = pool.submit(self._lire_un, ch, jets)
                    while not fut.done():
                        QApplication.processEvents()
                        time.sleep(0.01)
                    e = fut.result()
                    if e["extrait"] is not None:
                        conversion.verifier_police(self.ws, e["extrait"])
                        e["deja"] = deja.get(e["extrait"].empreinte, [])
                        e["coche"] = not (e["extrait"].critiques or e["deja"])             # à vérifier ou déjà importé : décoché par défaut
                    self.entrees.append(e)
                    pd.setValue(k + 1)
                    QApplication.processEvents()
                    if pd.wasCanceled():
                        break
        finally:
            pd.close()
        self._remplir()

    def _jets(self):
        try:
            return self.ws.pack.table("jets_pour_toucher")
        except Exception:
            return None

    def _choix_jets(self, ex, combo):
        ex.choix_jets = combo.currentData()
        self.afficher_apercu()

    def ajouter_fichiers(self):
        fichiers, _ = QFileDialog.getOpenFileNames(self, "Fichiers GIMP", "", "GIMP (*.xcf)")
        if fichiers:
            self.ajouter(fichiers)

    def ajouter_dossier(self):
        d = QFileDialog.getExistingDirectory(self, "Dossier de fichiers XCF")
        if d:
            self.ajouter(p for p in Path(d).rglob("*") if p.is_file() and p.suffix.lower() == ".xcf")      # sous-dossiers compris (SORTS/<famille>/FRONT…)

    def retirer(self):
        lignes = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for r in lignes:
            del self.entrees[r]
        self._remplir()

    def _remplir(self):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.entrees))
        for r, e in enumerate(self.entrees):
            ex = e["extrait"]
            it = QTableWidgetItem(e["chemin"].name)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | (Qt.ItemIsUserCheckable if ex else Qt.NoItemFlags))
            it.setCheckState(Qt.Checked if ex and e.get("coche", True) else Qt.Unchecked)
            self.table.setItem(r, COL_FICHIER, it)
            rem = e["erreur"] or " ".join(([tr("DÉJÀ IMPORTÉ ({c}).", c=", ".join(e["deja"][:3]) + ("…" if len(e["deja"]) > 3 else ""))] if e.get("deja") else [])
                                          + ([tr("À VÉRIFIER.")] if ex.critiques else []) + ex.avertissements)
            for c, txt in ((COL_GABARIT, tr(extraction.LIBELLES_STYLES.get(ex.variante, ex.profil.capitalize())) if ex else "—"), (COL_TITRE, ex.titre if ex else ""),
                           (COL_ILLUS, str(len(ex.illustrations)) if ex else ""), (COL_REMARQUES, rem)):
                cell = QTableWidgetItem(txt)
                cell.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.table.setItem(r, c, cell)
            if ex and ex.divergences:                       # jets importés ≠ table : deux choix, l'importé par défaut
                combo = QComboBox()
                for cle, lib in CHOIX_JETS:
                    combo.addItem(lib, cle)
                combo.setCurrentIndex([c for c, _ in CHOIX_JETS].index(ex.choix_jets))
                combo.currentIndexChanged.connect(lambda _i, ex=ex, combo=combo: self._choix_jets(ex, combo))
                self.table.setCellWidget(r, COL_JETS, combo)
            else:
                cell = QTableWidgetItem("—" if ex and ex.profil in ("monstre", "bestiaire") else "")
                cell.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.table.setItem(r, COL_JETS, cell)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setSectionResizeMode(COL_REMARQUES, QHeaderView.Stretch)
        self.table.blockSignals(False)
        self._maj_bouton()
        if self.entrees and not self.table.selectedIndexes():
            self.table.selectRow(0)
        self.afficher_apercu()

    def _item_modifie(self, item):
        if item.column() == COL_FICHIER and 0 <= item.row() < len(self.entrees):
            self.entrees[item.row()]["coche"] = item.checkState() == Qt.Checked           # le choix de l'utilisateur survit au rafraîchissement
        self._maj_bouton()

    def selection_a_importer(self) -> list[dict]:
        return [e for r, e in enumerate(self.entrees)
                if e["extrait"] and self.table.item(r, COL_FICHIER) is not None and self.table.item(r, COL_FICHIER).checkState() == Qt.Checked]

    def _maj_bouton(self):
        n = len(self.selection_a_importer())
        self.b_import.setEnabled(n > 0)
        self.b_import.setText((tr("Importer {n} cartes", n=n) if n > 1 else tr("Importer {n} carte", n=n)) if n else tr("Importer"))

    # ------------------------------------------------------------------ aperçu (rendu YACM réel, images dans un dossier temporaire)
    def afficher_apercu(self):
        lignes = sorted({i.row() for i in self.table.selectedIndexes()})
        if not lignes or lignes[0] >= len(self.entrees):
            return
        e = self.entrees[lignes[0]]
        if not e["extrait"]:
            self.apercu.setPixmap(QPixmap())
            self.apercu.setText(e["erreur"] or "")
            return
        from yacm_engine.graph import render_card
        try:
            with tempfile.TemporaryDirectory() as tmp:
                couches = [Path(tmp) / "ressources"] + self.ws.layer_dirs()
                (Path(tmp) / "ressources").mkdir()
                self.ws.pack.set_layers(couches)
                try:
                    carte = conversion.construire_carte(self.ws, e["extrait"], Path(tmp) / "ressources", self.cb_contour.isChecked())
                    img = render_card(carte, self.ws.pack, scale=0.5)
                finally:
                    self.ws.apply_layers()
            self.apercu.setText("")
            self.apercu.setPixmap(QPixmap.fromImage(img))
        except Exception as exc:
            self.apercu.setPixmap(QPixmap())
            self.apercu.setText(tr("Aperçu impossible : {e}", e=f"{type(exc).__name__}: {exc}"))

    # ------------------------------------------------------------------ import
    def importer(self):
        choix = self.selection_a_importer()
        if not choix:
            return
        try:
            with self.ws.journaled(f"Import XCF ({len(choix)} carte{'s' if len(choix) > 1 else ''})", None, "extension", min_cards=1):
                pd = self._progression(tr("Création des cartes…"), len(choix))

                def avance(i, n, titre):
                    pd.setValue(min(i, n))
                    if titre:
                        pd.setLabelText(tr("Carte {i}/{n} : {t}", i=i + 1, n=n, t=titre))
                    QApplication.processEvents()
                    return not pd.wasCanceled()

                try:
                    self.crees = conversion.importer(self.ws, [e["extrait"] for e in choix], self.cb_contour.isChecked(), avance, self.cb_numeros.isChecked())
                finally:
                    pd.close()
        except Exception as exc:
            QMessageBox.warning(self, tr("Importeur XCF"), tr("L'import a échoué : {e}", e=f"{type(exc).__name__}: {exc}"))
            return
        self.accept()
