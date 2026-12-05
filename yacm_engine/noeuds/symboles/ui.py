"""Widget « symboles » : une rangée d'icônes (clic = changer ou retirer le symbole), un bouton « + » pour en ajouter, et le bouton de gestion de la collection."""
from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QToolButton, QWidget

from yacm_app.choix_collection import bouton_gerer
from yacm_app.interface import FW
from yacm_app.widgets import _row
from yacm_engine.i18n import tr

COTE = 24


class Symboles(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.options = [o for o in (ctx.params.get("options") or []) if not o.get("libre")]
        self.cles: list[str] = []
        self.rangee = QHBoxLayout()
        self.rangee.setContentsMargins(0, 0, 0, 0)
        zone = QWidget()
        zone.setLayout(self.rangee)
        self.widget = _row(*[QLabel(ctx.libelle()), None, zone] + [w for w in (bouton_gerer(self, ctx.params.get("options") or []),) if w is not None])

    # -- carte <-> widget
    def load(self, card):
        valeur = self.get(card, []) or []
        self.cles = [str(v) for v in valeur] if isinstance(valeur, list) else []
        self._remplir()

    def apply(self, card):
        self.put(card, list(self.cles))

    # -- affichage
    def _option(self, cle):
        return next((o for o in (self.ctx.params.get("options") or []) if str(o["valeur"]) == str(cle)), None)

    def _icone(self, cle) -> QIcon:
        o = self._option(cle)
        img = self.ctx.data.image(o.get("image")) if o and o.get("image") else None
        return QIcon(QPixmap.fromImage(img).scaled(COTE, COTE)) if img is not None and not img.isNull() else QIcon()

    @staticmethod
    def _libelle(o) -> str:
        return tr(str(o.get("libelle", o["valeur"])))

    def _remplir(self):
        while self.rangee.count():
            w = self.rangee.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        for i, cle in enumerate(self.cles):
            self.rangee.addWidget(self._bouton(i, cle))
        self.rangee.addWidget(self._bouton(None, None))

    def _bouton(self, i, cle) -> QToolButton:
        b = QToolButton()
        if cle is None:
            b.setText("+")
            b.setToolTip(tr("Ajouter un symbole"))
        else:
            b.setIcon(self._icone(cle))
            b.setIconSize(QSize(COTE, COTE))
            b.setToolTip(self._libelle(self._option(cle) or {"valeur": cle}))
        b.clicked.connect(lambda _=False, i=i, b=b: self._menu(i, b))
        return b

    # -- modification
    def _menu(self, i, bouton):
        menu = QMenu(bouton)
        for o in self.options:
            if not o.get("masque"):                                               # une entrée masquée n'est plus proposée (la carte qui l'a déjà gardée la conserve)
                menu.addAction(self._icone(o["valeur"]), self._libelle(o)).setData(str(o["valeur"]))
        if i is not None:
            menu.addSeparator()
            menu.addAction(tr("Retirer ce symbole")).setData(None)
        act = menu.exec(bouton.mapToGlobal(bouton.rect().bottomLeft()))
        if act is not None:
            self.changer(i, act.data())

    def changer(self, i, cle):
        """Ajoute (i = None), remplace ou retire (cle = None) un symbole, puis enregistre."""
        if i is None:
            self.cles.append(cle)
        elif cle is None:
            self.cles.pop(i)
        else:
            self.cles[i] = cle
        self._remplir()
        self.ctx.edited(self, None)                                               # une étape d'historique par ajout, changement ou retrait (pas de fusion de geste)


def creer(nom, ctx):
    return Symboles(ctx)
