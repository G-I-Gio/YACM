"""Liste déroulante avec champ de recherche (comme le choix de police) et boutons d'action en bas de la liste."""
from __future__ import annotations

import unicodedata

from PySide6.QtCore import QEvent, QPoint, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QComboBox, QFrame, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from yacm_engine.i18n import tr


def _sans_accent(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")


class _Popup(QFrame):
    def __init__(self, combo: "ComboRecherche"):
        super().__init__(combo, Qt.Popup)
        self.combo = combo
        self.setFrameShape(QFrame.StyledPanel)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText(combo.invite)
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self._filtrer)
        self.recherche.installEventFilter(self)
        lay.addWidget(self.recherche)
        self.liste = QListWidget()
        self.liste.itemClicked.connect(self._choisir)
        lay.addWidget(self.liste, 1)
        self.vide = QLabel(tr("Aucun résultat."))
        self.vide.setObjectName("muted")
        self.vide.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.vide)
        for i in range(combo.count()):
            it = QListWidgetItem(combo.itemText(i))
            it.setData(Qt.UserRole, i)
            self.liste.addItem(it)
            if i == combo.currentIndex():
                self.liste.setCurrentItem(it)
        for ident, libelle in combo.actions:
            b = QPushButton(libelle)
            b.clicked.connect(lambda _=False, a=ident: self._action(a))
            lay.addWidget(b)
        self.resize(max(combo.width(), 280), 320)
        self._filtrer("")

    def _filtrer(self, texte: str) -> None:
        mots = _sans_accent(texte).split()
        visibles = []
        for i in range(self.liste.count()):
            it = self.liste.item(i)
            ok = all(m in _sans_accent(it.text()) for m in mots)
            it.setHidden(not ok)
            if ok:
                visibles.append(it)
        self.vide.setVisible(not visibles)
        self.liste.setVisible(bool(visibles))
        cur = self.liste.currentItem()
        if visibles and (cur is None or cur.isHidden() or mots):
            self.liste.setCurrentItem(visibles[0])

    def _choisir(self, it) -> None:
        self.close()
        self.combo.setCurrentIndex(it.data(Qt.UserRole))

    def _action(self, ident: str) -> None:
        self.close()
        self.combo.action.emit(ident)

    def eventFilter(self, obj, ev):
        if obj is self.recherche and ev.type() == QEvent.KeyPress:
            k = ev.key()
            if k in (Qt.Key_Return, Qt.Key_Enter):
                it = self.liste.currentItem()
                if it is not None and not it.isHidden():
                    self._choisir(it)
                return True
            if k in (Qt.Key_Down, Qt.Key_Up):
                vis = [self.liste.item(i) for i in range(self.liste.count()) if not self.liste.item(i).isHidden()]
                cur = self.liste.currentItem()
                if vis:
                    j = vis.index(cur) if cur in vis else -1
                    self.liste.setCurrentItem(vis[max(0, min(len(vis) - 1, j + (1 if k == Qt.Key_Down else -1)))])
                return True
        return super().eventFilter(obj, ev)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.recherche.setFocus()


class ComboRecherche(QComboBox):
    """Une liste ordinaire (addItem, currentData…) dont le menu s'ouvre avec un champ de recherche.
    `actions` : [(identifiant, libellé)] boutons sous la liste ; un clic émet `action(identifiant)`."""

    action = Signal(str)

    def __init__(self, actions=(), invite: str = "", parent=None):
        super().__init__(parent)
        self.actions = list(actions)
        self.invite = invite or tr("Rechercher…")
        self._popup = None

    def showPopup(self):
        self._popup = _Popup(self)
        self._popup.move(self._position(self._popup))
        self._popup.show()

    def _position(self, popup) -> QPoint:
        """Sous la liste, sans jamais dépasser de l'écran : décalé vers la gauche si besoin, ou au-dessus quand il n'y a pas la place dessous."""
        ecran = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        w, h = popup.width(), popup.height()
        bas = self.mapToGlobal(self.rect().bottomLeft())
        x = max(ecran.left(), min(bas.x(), ecran.right() - w + 1))
        y = bas.y()
        if y + h > ecran.bottom() + 1:
            y = max(ecran.top(), self.mapToGlobal(self.rect().topLeft()).y() - h)
        return QPoint(x, max(ecran.top(), min(y, ecran.bottom() - h + 1)))

    def hidePopup(self):
        if self._popup is not None:
            self._popup.close()
            self._popup = None
