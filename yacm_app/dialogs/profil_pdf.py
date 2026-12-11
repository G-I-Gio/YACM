"""Fenêtres des profils d'export PDF : choisir un profil à appliquer, enregistrer les réglages comme profil."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPushButton,
                               QVBoxLayout)

from yacm_engine import profils_pdf as P
from yacm_engine.i18n import N_, tr
from ..couleurs_ui import AVERTISSEMENT

LIBELLES_SECTIONS = {"carte": N_("Carte"), "papier": N_("Papier"), "reperes": N_("Repères"), "calage": N_("Calage")}
LIBELLES_ORIGINES = {"DATA": N_("pack"), "USERDATA": N_("moi"), "FICHIER": N_("fichier")}
PAR_DEFAUT = ("carte", "papier", "reperes")                      # sections cochées d'office à l'enregistrement : le calage dépend de la machine, on ne le propose pas d'emblée


def nom_affiche(profil: dict) -> str:
    """Nom d'un profil pour l'écran (le profil implicite du pack est traduit)."""
    return tr(profil["nom"]) if profil.get("id") == P.ID_DEFAUT_PACK else profil["nom"]


class ChoisirProfilDialog(QDialog):
    """Un profil de la bibliothèque et les sections à appliquer. `choix` : (profil, [sections]) après validation, sinon None."""

    def __init__(self, profils: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Appliquer un profil"))
        self.setMinimumWidth(420)
        self.choix: tuple[dict, list[str]] | None = None
        self._profils = list(profils.values())
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("Seules les sections cochées remplacent vos réglages actuels.")))
        self.liste = QListWidget()
        for p in self._profils:
            item = QListWidgetItem(f"{nom_affiche(p)}  ({tr(LIBELLES_ORIGINES.get(p.get('_origine'), ''))})")
            item.setToolTip(", ".join(tr(LIBELLES_SECTIONS[s]) for s in P.sections_du_profil(p)))
            self.liste.addItem(item)
        self.liste.currentRowChanged.connect(self._profil_choisi)
        lay.addWidget(self.liste)
        self.cases: dict[str, QCheckBox] = {}
        for s in P.SECTIONS:
            c = QCheckBox(tr(LIBELLES_SECTIONS[s]))
            self.cases[s] = c
            lay.addWidget(c)
        self.boutons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.boutons.button(QDialogButtonBox.Ok).setText(tr("Appliquer"))
        self.boutons.button(QDialogButtonBox.Cancel).setText(tr("Annuler"))
        self.boutons.accepted.connect(self._valider)
        self.boutons.rejected.connect(self.reject)
        lay.addWidget(self.boutons)
        if self._profils:
            self.liste.setCurrentRow(0)
        else:
            lay.insertWidget(1, QLabel(tr("Aucun profil disponible.")))
            self._profil_choisi(-1)

    def _profil_choisi(self, ligne: int) -> None:
        p = self._profils[ligne] if 0 <= ligne < len(self._profils) else None
        presentes = P.sections_du_profil(p) if p else []
        for s, c in self.cases.items():
            c.setEnabled(s in presentes)
            c.setChecked(s in presentes)
        self.boutons.button(QDialogButtonBox.Ok).setEnabled(p is not None)

    def _valider(self) -> None:
        ligne = self.liste.currentRow()
        sections = [s for s, c in self.cases.items() if c.isChecked() and c.isEnabled()]
        if 0 <= ligne < len(self._profils) and sections:
            self.choix = (self._profils[ligne], sections)
            self.accept()


class EnregistrerProfilDialog(QDialog):
    """Nom, sections à garder et (facultatif) un de mes profils à remplacer. `resultat` : (nom, [sections], identifiant à remplacer ou None), sinon None."""

    def __init__(self, mes_profils: list[dict], peut_creer: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Enregistrer comme profil"))
        self.setMinimumWidth(380)
        self.resultat: tuple[str, list[str], str | None] | None = None
        self._mes = mes_profils
        lay = QVBoxLayout(self)
        self.cb_cible = QComboBox()
        if peut_creer:
            self.cb_cible.addItem(tr("Nouveau profil"), None)
        for p in mes_profils:
            self.cb_cible.addItem(tr("Remplacer « {n} »", n=p["nom"]), p["id"])
        self.cb_cible.currentIndexChanged.connect(self._cible_choisie)
        lay.addWidget(self.cb_cible)
        self.nom = QLineEdit()
        self.nom.setPlaceholderText(tr("Nom du profil"))
        lay.addWidget(self.nom)
        lay.addWidget(QLabel(tr("Sections à enregistrer :")))
        self.cases: dict[str, QCheckBox] = {}
        for s in P.SECTIONS:
            c = QCheckBox(tr(LIBELLES_SECTIONS[s]))
            c.setChecked(s in PAR_DEFAUT)
            self.cases[s] = c
            lay.addWidget(c)
        self.cases["calage"].setToolTip(tr("Le calage dépend de votre imprimante : à enregistrer seulement dans un profil à vous."))
        self.info = QLabel("" if self.cb_cible.count() else tr("Ce pack ne permet pas de créer ses propres profils d'impression."))
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        self.boutons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.boutons.button(QDialogButtonBox.Ok).setText(tr("Enregistrer"))
        self.boutons.button(QDialogButtonBox.Cancel).setText(tr("Annuler"))
        self.boutons.button(QDialogButtonBox.Ok).setEnabled(self.cb_cible.count() > 0)
        self.boutons.accepted.connect(self._valider)
        self.boutons.rejected.connect(self.reject)
        lay.addWidget(self.boutons)
        self._cible_choisie()

    def _cible_choisie(self, *_) -> None:
        pid = self.cb_cible.currentData()
        existant = next((p for p in self._mes if p["id"] == pid), None)
        if existant is not None:
            self.nom.setText(existant["nom"])

    def _valider(self) -> None:
        nom = self.nom.text().strip()
        sections = [s for s, c in self.cases.items() if c.isChecked()]
        if nom and sections and self.cb_cible.count():
            self.resultat = (nom, sections, self.cb_cible.currentData())
            self.accept()
        else:
            self.info.setText(tr("Donnez un nom au profil et cochez au moins une section."))
            self.info.setStyleSheet(f"color:{AVERTISSEMENT};")
            self.nom.setFocus(Qt.OtherFocusReason)


class ConflitProfilDialog(QDialog):
    """Ma version et celle du fichier pour un même profil d'impression. `choix` : « miens », « fichier » ou « deux » (None : on ne tranche pas)."""

    def __init__(self, conflit: dict, restants: int = 0, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Profil d'impression en conflit"))
        self.choix: str | None = None
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(tr("Ce deck contient une autre version du profil « {n} », qui est aussi dans vos profils. Laquelle garder ?", n=nom_affiche(conflit["mien"]))))
        cotes = QHBoxLayout()
        for titre, p in ((tr("Ma version"), conflit["mien"]), (tr("Version du fichier"), conflit["fichier"])):
            col = QVBoxLayout()
            col.addWidget(QLabel(f"<b>{titre}</b>"))
            col.addWidget(QLabel(", ".join(tr(LIBELLES_SECTIONS[s]) for s in P.sections_du_profil(p))))
            cotes.addLayout(col)
        lay.addLayout(cotes)
        self.chk_tous = QCheckBox(tr("Appliquer à tous les conflits de ce deck ({k} autre(s))", k=restants))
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
