"""Liste des dégradés du sélecteur de peinture : champ de recherche et liste rangée (favoris, récents, puis groupes), sans limite pratique de taille.
Les lignes sont fournies à la demande par un modèle : seules les lignes visibles dessinent leur pastille (quelques milliers de dégradés restent fluides)."""
from __future__ import annotations

from PySide6.QtCore import QAbstractListModel, QEvent, QModelIndex, QSize, Qt, Signal
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QLabel, QLineEdit, QListView, QMenu, QVBoxLayout, QWidget

from yacm_engine import recherche_palette as rech
from yacm_engine.i18n import dname, tr


NB_RECENTS = 8                      # récents montrés en tête de la liste (la configuration en garde 30)
ROLE_ID = Qt.UserRole + 1


class ModeleDegrades(QAbstractListModel):
    """Lignes : `("titre", texte)` ou `("degrade", identifiant)`. Les pastilles sont dessinées à la première demande puis gardées."""

    def __init__(self, data, parent=None, taille: tuple[int, int] = (44, 18)):
        super().__init__(parent)
        self.data_, self.lignes, self._icones, self._favoris, self.taille = data, [], {}, set(), taille

    def remplacer(self, lignes: list[tuple[str, str]], favoris) -> None:
        self.beginResetModel()
        self.lignes, self._favoris = lignes, set(favoris)
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.lignes)

    def flags(self, index):
        if not index.isValid() or self.lignes[index.row()][0] == "titre":
            return Qt.ItemIsEnabled
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable

    def _icone(self, did: str) -> QIcon:
        if did not in self._icones:
            from .widgets_peinture import swatch_pixmap                    # import tardif : widgets_peinture importe ce module
            self._icones[did] = QIcon(swatch_pixmap(self.data_.peinture_degrade(did), *self.taille))
        return self._icones[did]

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        genre, valeur = self.lignes[index.row()]
        if genre == "titre":
            if role == Qt.DisplayRole:
                return valeur
            if role == Qt.FontRole:
                f = QFont()
                f.setBold(True)
                return f
            return None
        e = self.data_.degrades.get(valeur) or {}
        if role == Qt.DisplayRole:
            verrou = "  🔒" if e.get("modifiable") is False and e.get("_origine") == "DATA" else ""         # dégradé du pack qui ne sert pas de point de départ
            return ("★ " if valeur in self._favoris else "") + dname(e) + verrou
        if role == Qt.DecorationRole:
            return self._icone(valeur)
        if role == ROLE_ID:
            return valeur
        if role == Qt.ToolTipRole:
            return " · ".join(x for x in (rech.groupe_valide(e.get("groupe")), ", ".join(self.data_.etiquettes_degrade(valeur))) if x)
        return None


class ListeDegrades(QWidget):
    """Recherche + liste. `choisi(id)` : un dégradé est choisi ; `demande(action, id)` : « modifier », « renommer », « supprimer » ou « etiquettes » (à traiter hors du menu)."""

    choisi = Signal(str)
    demande = Signal(str, str)

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 4)
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText(tr("Rechercher un dégradé (nom, groupe, étiquette)…"))
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self.remplir)
        self.recherche.installEventFilter(self)
        lay.addWidget(self.recherche)
        self.modele = ModeleDegrades(data, self)
        self.vue = QListView()
        self.vue.setModel(self.modele)
        self.vue.setUniformItemSizes(True)
        self.vue.setIconSize(QSize(44, 18))
        self.vue.setMinimumSize(300, 260)
        self.vue.setContextMenuPolicy(Qt.CustomContextMenu)
        self.vue.customContextMenuRequested.connect(self._menu_contextuel)
        self.vue.clicked.connect(self._choisir)
        lay.addWidget(self.vue)
        self.etat = QLabel()
        self.etat.setObjectName("muted")
        lay.addWidget(self.etat)
        self.remplir()

    def showEvent(self, e):
        super().showEvent(e)
        self.recherche.setFocus()                                                   # on tape tout de suite, sans cliquer dans le champ

    # ------------------------------------------------------------------ contenu
    def lignes(self, requete: str) -> list[tuple[str, str]]:
        """Recherche : résultats à plat, favoris d'abord. Sans recherche : Favoris, Récents, puis les groupes (le nom de l'origine à défaut de groupe)."""
        ids = self.data.chercher_degrades(requete)
        if requete.strip():
            return [("degrade", i) for i in ids]
        existants = set(ids)
        out: list[tuple[str, str]] = []
        for titre, liste in ((tr("Favoris"), self.data.favoris_degrades()), (tr("Récents"), self.data.recents_degrades()[:NB_RECENTS])):
            liste = [i for i in liste if i in existants]
            if liste:
                out += [("titre", titre), *(("degrade", i) for i in liste)]
        for origine, titre in (("DATA", tr("Dégradés du pack")), ("USERDATA", tr("Mes dégradés")), ("FICHIER", tr("Dégradés de ce fichier"))):
            ici = {i: self.data.degrades[i] for i in ids if self.data.degrades[i].get("_origine") == origine}
            for groupe, membres in rech.regrouper(list(ici), ici, titre):
                out += [("titre", groupe), *(("degrade", i) for i in membres)]
        return out

    def remplir(self, *_):
        requete = self.recherche.text()
        lignes = self.lignes(requete)
        self.modele.remplacer(lignes, self.data.favoris_degrades())
        n = sum(1 for g, _ in lignes if g == "degrade")
        total = len(self.data.degrades)
        self.etat.setText(tr("Aucun dégradé ne correspond.") if not n and requete.strip() else tr("{n} dégradé(s)", n=n) if requete.strip() else tr("{n} dégradé(s)", n=total))
        self._selectionner(0, 1)

    def _selectionner(self, depart: int, pas: int) -> None:
        """Sélectionne la première ligne choisissable à partir de `depart` (dans le sens `pas`) ; sans effet s'il n'y en a pas."""
        i = depart
        while 0 <= i < self.modele.rowCount():
            if self.modele.lignes[i][0] == "degrade":
                self.vue.setCurrentIndex(self.modele.index(i))
                return
            i += pas

    # ------------------------------------------------------------------ actions
    def identifiant_courant(self) -> str | None:
        i = self.vue.currentIndex()
        return self.modele.data(i, ROLE_ID) if i.isValid() else None

    def _choisir(self, index) -> None:
        did = self.modele.data(index, ROLE_ID)
        if did:
            self.choisi.emit(did)

    def eventFilter(self, obj, ev):
        """Dans le champ de recherche : flèches et page haut/bas déplacent la sélection, Entrée choisit."""
        if obj is self.recherche and ev.type() == QEvent.KeyPress:
            k = ev.key()
            cur = self.vue.currentIndex().row()
            if k in (Qt.Key_Down, Qt.Key_Up):
                pas = 1 if k == Qt.Key_Down else -1
                self._selectionner(cur + pas, pas)
                return True
            if k in (Qt.Key_PageDown, Qt.Key_PageUp):
                pas = 8 if k == Qt.Key_PageDown else -8
                self._selectionner(max(0, min(self.modele.rowCount() - 1, cur + pas)), 1 if pas > 0 else -1)
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter):
                if self.identifiant_courant():
                    self.choisi.emit(self.identifiant_courant())
                return True
        return super().eventFilter(obj, ev)

    @staticmethod
    def _afficher(menu: QMenu, pos):
        return menu.exec(pos)

    def _menu_contextuel(self, pos) -> None:
        """Clic droit : favori pour tous les dégradés ; modifier, renommer, étiquettes et supprimer pour les miens (étiquettes aussi pour les autres, en privé)."""
        index = self.vue.indexAt(pos)
        did = self.modele.data(index, ROLE_ID) if index.isValid() else None
        if not did:
            return
        m = QMenu(self)
        fav = did in self.data.favoris_degrades()
        actions = {m.addAction(tr("Retirer des favoris") if fav else tr("Ajouter aux favoris")): "favori"}
        if self.data.degrades[did].get("_origine") == "USERDATA":
            actions[m.addAction(tr("Modifier…"))] = "modifier"
            actions[m.addAction(tr("Renommer…"))] = "renommer"
        actions[m.addAction(tr("Étiquettes…"))] = "etiquettes"
        if self.data.degrades[did].get("_origine") == "USERDATA":
            actions[m.addAction(tr("Supprimer…"))] = "supprimer"
        r = self._afficher(m, self.vue.viewport().mapToGlobal(pos))
        if r is None:
            return
        if actions[r] == "favori":
            self.data.basculer_favori_degrade(did)
            self.remplir()
        else:
            self.demande.emit(actions[r], did)
