"""Conflit de dégradé à l'ouverture d'un projet : ma version et celle du fichier côte à côte ; on choisit laquelle garde la place."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from yacm_engine.i18n import dname, tr

from ..widgets_peinture import swatch_pixmap


class ConflitDegradeDialog(QDialog):
    """Une version à moi et une version du fichier pour le même dégradé. `choix` : « miens », « fichier » ou « deux » (None : on ne tranche pas)."""

    def __init__(self, conflit: dict, restants: int = 0, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Dégradé en conflit"))
        self.choix: str | None = None
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("Ce projet contient une autre version de « {n} », qui est aussi dans vos dégradés. Laquelle garder ?", n=dname(conflit["mien"]))))
        cotes = QHBoxLayout()
        for titre, entree in ((tr("Ma version"), conflit["mien"]), (tr("Version du fichier"), conflit["fichier"])):
            col = QVBoxLayout()
            col.addWidget(QLabel(f"<b>{titre}</b>"))
            apercu = QLabel()
            apercu.setPixmap(swatch_pixmap({"type": "degrade", "stops": entree["stops"]}, 200, 70))
            col.addWidget(apercu)
            col.addWidget(QLabel(dname(entree)))
            cotes.addLayout(col)
        lay.addLayout(cotes)
        self.chk_tous = QCheckBox(tr("Appliquer à tous les conflits de ce projet ({k} autre(s))", k=restants))
        self.chk_tous.setVisible(restants > 0)
        lay.addWidget(self.chk_tous)
        rang = QHBoxLayout()
        for texte, valeur in ((tr("Garder ma version"), "miens"), (tr("Utiliser celle du fichier"), "fichier"), (tr("Garder les deux"), "deux")):
            b = QPushButton(texte)
            b.clicked.connect(lambda _=False, v=valeur: self._choisir(v))
            rang.addWidget(b)
        b = QPushButton(tr("Plus tard"))
        b.clicked.connect(self.reject)
        rang.addWidget(b)
        lay.addLayout(rang)

    def _choisir(self, valeur: str):
        self.choix = valeur
        self.accept()

    def pour_tous(self) -> bool:
        return self.chk_tous.isChecked()
