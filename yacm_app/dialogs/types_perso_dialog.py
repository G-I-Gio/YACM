"""Mes types de carte : copie, export, import, suppression, versions de sécurité."""
from __future__ import annotations


from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout

from yacm_engine.i18n import dname, tr
from ..confirmations import confirmer
from ..erreurs import afficher_erreur


class TypesPersoDialog(QDialog):
    """Vos types de carte : copier un type du pack (ou l'un des vôtres) pour en faire autre chose, voir leur état, les supprimer.
    La copie est indépendante : elle ne suit plus le type d'origine. `cree` = identifiant du dernier type créé (ou None)."""

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.cree: str | None = None
        self.ouvrir = False                              # le type copié doit s'ouvrir directement en édition (la fenêtre se ferme après la copie)
        self.setWindowTitle(tr("Types personnels"))
        self.resize(640, 460)
        lay = QVBoxLayout(self)
        intro = QLabel(tr("Copiez un type de carte pour en faire un autre : la copie est entièrement indépendante (elle ne suit plus l'original) "
                          "et reste dans vos fichiers (USERDATA). Ses variantes sont copiées avec lui."))
        intro.setObjectName("muted")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self._ligne_copie(lay)
        lay.addWidget(QLabel(tr("Vos types :")))
        self.liste = QListWidget()
        self.liste.itemSelectionChanged.connect(self._maj)
        lay.addWidget(self.liste, 1)
        self.detail = QLabel("")
        self.detail.setObjectName("muted")
        self.detail.setWordWrap(True)
        lay.addWidget(self.detail)
        bas = QHBoxLayout()
        self.b_del = QPushButton(tr("Supprimer…"))
        self.b_del.clicked.connect(self._supprimer)
        bas.addWidget(self.b_del)
        self.b_exp = QPushButton(tr("Exporter…"))
        self.b_exp.setToolTip(tr("Écrit ce type (variantes, images, polices, tables) dans un fichier .yacmtype à partager"))
        self.b_exp.clicked.connect(self._exporter)
        bas.addWidget(self.b_exp)
        b_imp = QPushButton(tr("Importer un type…"))
        b_imp.setToolTip(tr("Ajoute à vos types celui d'un fichier .yacmtype (rien n'est remplacé)"))
        b_imp.clicked.connect(self._importer)
        bas.addWidget(b_imp)
        bas.addStretch(1)
        b_close = QPushButton(tr("Fermer"))
        b_close.clicked.connect(self.accept)
        bas.addWidget(b_close)
        lay.addLayout(bas)
        self.remplir()

    def _ligne_copie(self, lay) -> None:
        """Choix du type à copier (et de sa variante), bouton « Copier… » et case « Ouvrir directement en édition »."""
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Copier le type :")))
        self.src = QComboBox()
        row.addWidget(self.src, 1)
        self.var = QComboBox()
        self.var.setToolTip(tr("Copier toutes les variantes du type, ou une seule"))
        row.addWidget(self.var, 1)
        self.src.currentIndexChanged.connect(self._remplir_variantes)
        self.b_copie = QPushButton(tr("Copier…"))
        self.b_copie.clicked.connect(self._copier)
        row.addWidget(self.b_copie)
        lay.addLayout(row)
        self.chk_ouvrir = QCheckBox(tr("Ouvrir directement le nouveau type en édition"))
        self.chk_ouvrir.setChecked(True)
        self.chk_ouvrir.setToolTip(tr("Après la copie, cette fenêtre se ferme et le type s'ouvre dans l'éditeur de type, prêt à recevoir des éléments."))
        lay.addWidget(self.chk_ouvrir)

    def _cur(self):
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it is not None else None

    def _remplir_variantes(self):
        """Liste des variantes du type choisi : « Toutes » ou une seule."""
        self.var.clear()
        self.var.addItem(tr("Toutes les variantes"), None)
        for sid in self.data.variants_of(self.src.currentData()) if self.src.currentData() else []:
            self.var.addItem(dname(self.data.styles[sid]), sid)

    def remplir(self):
        self.src.blockSignals(True)
        self.src.clear()
        for tid, nom in self.data.types_copiables():
            self.src.addItem(nom, tid)
        self.src.blockSignals(False)
        self._remplir_variantes()
        self.liste.clear()
        for i in self.data.types_perso():
            ok = i["etat"] == "ok"
            origine = (i.get("origine") or {}).get("type")
            txt = i["nom"] + (tr("  — copie de {o}", o=origine) if origine else "") + ("" if ok else tr("  (indisponible)"))
            it = QListWidgetItem(txt)
            it.setData(Qt.UserRole, i)
            if not ok:
                it.setForeground(QColor("#888888"))
            self.liste.addItem(it)
        if self.liste.count():
            self.liste.setCurrentRow(0)
        self._maj()

    def _maj(self):
        i = self._cur()
        self.b_del.setEnabled(i is not None)
        self.b_exp.setEnabled(i is not None and i["etat"] == "ok")
        self.b_copie.setEnabled(self.src.count() > 0)
        if i is None:
            self.detail.setText(tr("Aucun type personnel pour l'instant.") if not self.liste.count() else "")
            return
        lignes = []
        c = i.get("compatible") or {}
        lignes.append(tr("Compatible avec : {c}", c=tr("tous les packs") if c.get("mode") == "tous" else ", ".join(c.get("packs") or []) or "?"))
        if i["raisons"]:
            lignes.append(tr("Mis de côté : {r}. Les cartes de ce type s'ouvrent avec le type d'origine.", r="; ".join(i["raisons"])))
        lignes += [tr("Attention : {a}", a=a) for a in i["avertissements"]]
        self.detail.setText("\n".join(lignes))

    def _copier(self):
        tid = self.src.currentData()
        if not tid:
            return
        variante = self.var.currentData()
        base = self.src.currentText() + (f" — {self.var.currentText()}" if variante else "")
        nom, ok = QInputDialog.getText(self, tr("Copier un type"), tr("Nom du nouveau type :"), text=tr("{n} (perso)", n=base))
        if not ok or not nom.strip():
            return
        try:
            self.cree = self.data.dupliquer_type(tid, nom.strip(), variante)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Copier un type"), exc)
            return
        if self.chk_ouvrir.isChecked():
            self.ouvrir = True
            self.accept()
            return
        self.remplir()
        for r in range(self.liste.count()):
            if self.liste.item(r).data(Qt.UserRole)["id"] == self.cree:
                self.liste.setCurrentRow(r)

    def _exporter(self):
        i = self._cur()
        if i is None:
            return
        f, _ = QFileDialog.getSaveFileName(self, tr("Exporter le type"), f"{i['nom']}.yacmtype", tr("Type YACM") + " (*.yacmtype)")
        if not f:
            return
        try:
            ecrit = self.data.exporter_type_perso(i["id"], f)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Exporter le type"), exc)
            return
        QMessageBox.information(self, tr("Exporter le type"), tr("Type exporté : {f}", f=str(ecrit)))

    def _importer(self):
        f, _ = QFileDialog.getOpenFileName(self, tr("Importer un type"), "", tr("Type YACM") + " (*.yacmtype)")
        if not f:
            return
        try:
            self.cree = self.data.importer_type_perso(f)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Importer un type"), exc)
            return
        self.remplir()
        for r in range(self.liste.count()):
            if self.liste.item(r).data(Qt.UserRole)["id"] == self.cree:
                self.liste.setCurrentRow(r)

    def _supprimer(self):
        i = self._cur()
        if i is None:
            return
        if not confirmer(self, tr("Supprimer un type"),
                         tr("Supprimer « {n} » et ses variantes ? Les cartes qui l'utilisent ne sont pas effacées : elles s'ouvriront avec le type d'origine "
                            "si celui-ci existe.", n=i["nom"])):
            return
        try:
            self.data.supprimer_type_perso(i["id"])
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Supprimer un type"), exc)
            return
        self.remplir()


class VersionsDialog(QDialog):
    """Versions de sécurité d'un type personnel : la liste (la plus récente en premier) et « Restaurer ». `choisie` = nom de la version à restaurer."""

    def __init__(self, versions: list[dict], parent=None):
        super().__init__(parent)
        self.choisie: str | None = None
        self.setWindowTitle(tr("Restaurer une version précédente"))
        self.resize(520, 360)
        lay = QVBoxLayout(self)
        intro = QLabel(tr("Une copie du type est faite automatiquement avant chaque changement de structure (les 10 dernières sont gardées). "
                          "Restaurer remet le type dans l'état choisi ; l'état actuel est lui aussi gardé, donc rien n'est perdu."))
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        lay.addWidget(intro)
        self.liste = QListWidget()
        for v in versions:
            it = QListWidgetItem(f"{v['date']} — {v['motif']}")
            it.setData(Qt.UserRole, v["nom"])
            self.liste.addItem(it)
        if versions:
            self.liste.setCurrentRow(0)
        else:
            lay.addWidget(QLabel(tr("Aucune version pour l'instant.")))
        lay.addWidget(self.liste, 1)
        boutons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        boutons.button(QDialogButtonBox.Ok).setText(tr("Restaurer"))
        boutons.button(QDialogButtonBox.Ok).setEnabled(bool(versions))
        boutons.accepted.connect(self._ok)
        boutons.rejected.connect(self.reject)
        lay.addWidget(boutons)

    def _ok(self):
        it = self.liste.currentItem()
        if it is not None:
            self.choisie = it.data(Qt.UserRole)
            self.accept()
