"""Choix de la langue à la première utilisation : une liste (chaque langue sous son propre nom), la langue du système présélectionnée."""
from __future__ import annotations

from PySide6.QtCore import QLocale, Qt
from PySide6.QtWidgets import QDialog, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from yacm_engine import i18n
from yacm_engine.i18n import tr


def langue_du_systeme(codes: list[str], repli: str = "en") -> str:
    """La langue du système si l'interface la fournit (« fr_FR » → « fr »), sinon `repli`, sinon la première."""
    sys_code = QLocale.system().name().split("_")[0].lower()
    return sys_code if sys_code in codes else repli if repli in codes else codes[0]


class LangueDialog(QDialog):
    """La langue n'est pas encore choisie : textes identiques dans toutes les langues (en-tête écrit en trois langues). `code` : la langue retenue."""

    def __init__(self, dossiers_lang, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("YACM — Language · Langue · Idioma"))
        self.setMinimumWidth(380)
        langues = i18n.languages(dossiers_lang)
        lay = QVBoxLayout(self)
        titre = QLabel(tr("🌐  Language · Langue · Idioma"))
        titre.setStyleSheet("font-size:16px;font-weight:bold;")
        lay.addWidget(titre)
        self.liste = QListWidget()
        for code, nom in langues:
            etat = i18n.etat(dossiers_lang, code)
            it = QListWidgetItem(nom + ("" if etat == "complete" else "  " + tr("(beta)")))
            it.setData(Qt.UserRole, code)
            self.liste.addItem(it)
        defaut = langue_du_systeme([c for c, _ in langues])
        self.liste.setCurrentRow(next(i for i, (c, _) in enumerate(langues) if c == defaut))
        self.liste.itemDoubleClicked.connect(lambda _: self.accept())
        lay.addWidget(self.liste)
        ok = QPushButton(tr("OK"))
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        lay.addWidget(ok)

    @property
    def code(self) -> str:
        return self.liste.currentItem().data(Qt.UserRole)
