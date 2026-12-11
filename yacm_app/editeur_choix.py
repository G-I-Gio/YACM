"""Éditeur de la liste des choix d'un élément (liste de textes ou d'images) : une ligne par choix (nom affiché, texte ou aperçu de l'image),
▲ ▼ pour l'ordre, ✕ pour retirer, « Ajouter un choix… ». Le même widget sert dans la fenêtre d'ajout d'un élément et dans ses réglages ⚙."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QGridLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QToolButton, QVBoxLayout, QWidget

from yacm_engine.i18n import tr


class EditeurChoix(QWidget):
    """`genre` : « texte » ou « image ». `rangees` : les choix de départ ({valeur, libelle, texte, apercu}). `minimum` : nombre de choix en dessous duquel on ne retire plus ; `hauteur_max` : hauteur de la zone des lignes (pixels)."""

    def __init__(self, genre: str, rangees: list[dict], minimum: int = 1, parent=None, hauteur_max: int = 220, data=None):
        super().__init__(parent)
        self.genre, self.minimum, self._data = genre, minimum, data          # `data` : l'espace de travail, pour la bibliothèque d'images (listes d'images)
        self.rangees = [{"valeur": r.get("valeur"), "libelle": str(r.get("libelle", r.get("valeur", ""))), "texte": str(r.get("texte", "")),
                         "apercu": r.get("apercu"), "fichier": r.get("fichier")} for r in rangees]
        self._etat_initial = self.etat()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        fond = QWidget()
        self._grille = QGridLayout(fond)
        zone.setWidget(fond)
        zone.setMinimumHeight(150)
        zone.setMaximumHeight(hauteur_max)
        lay.addWidget(zone)
        b_add = QPushButton(tr("＋ Ajouter un choix…"))
        b_add.clicked.connect(self.ajouter)
        lay.addWidget(b_add)
        self._dessiner()

    # ------------------------------------------------------------------ lecture
    def _lire_champs(self) -> None:
        for r in self.rangees:
            if r.get("champ") is not None:
                r["libelle"] = r["champ"].text()
                if r.get("ct") is not None:
                    r["texte"] = r["ct"].text()

    def etat(self) -> list[tuple]:
        """(valeur, nom affiché, texte) de chaque choix : sert à savoir si la liste a changé."""
        self._lire_champs()
        return [(r["valeur"], r["libelle"].strip(), r["texte"]) for r in self.rangees]

    def modifiee(self) -> bool:
        return self.etat() != [(v, l.strip(), t) for v, l, t in self._etat_initial]

    def noms_valides(self) -> bool:
        self._lire_champs()
        return all(r["libelle"].strip() for r in self.rangees)

    def liste_reglage(self) -> list[dict]:
        """La liste telle que l'attend le réglage `choix_liste` : une `valeur` connue garde son choix, sans `valeur` c'est un nouveau choix."""
        self._lire_champs()
        return [{"valeur": r["valeur"], "libelle": r["libelle"].strip(), **({"texte": r["texte"]} if self.genre == "texte" else {}),
                 **({"fichier": r["fichier"]} if r["fichier"] else {})} for r in self.rangees]

    def reponse_creation(self) -> list[dict]:
        """La liste telle que l'attend une question de recette : `libelle` + `texte` (liste de textes), `fichier` + `nom` (liste d'images)."""
        self._lire_champs()
        if self.genre == "texte":
            return [{"libelle": r["libelle"].strip(), "texte": r["texte"]} for r in self.rangees if r["libelle"].strip()]
        return [{"fichier": r["fichier"], "nom": r["libelle"].strip()} for r in self.rangees if r["fichier"]]

    # ------------------------------------------------------------------ dessin et actions
    def _dessiner(self) -> None:
        g = self._grille
        self._lire_champs()
        while g.count():
            w = g.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        texte = self.genre == "texte"
        for n, r in enumerate(self.rangees):
            col = 0
            if not texte:
                ap = QLabel()
                ap.setFixedSize(44, 44)
                ap.setAlignment(Qt.AlignCenter)
                pm = QPixmap(r.get("fichier") or r.get("apercu") or "")
                if not pm.isNull():
                    ap.setPixmap(pm.scaled(40, 40, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                g.addWidget(ap, n, col)
                col += 1
            r["champ"] = QLineEdit(r["libelle"])
            g.addWidget(r["champ"], n, col)
            col += 1
            r["ct"] = None
            if texte:
                r["ct"] = QLineEdit(r["texte"])
                r["ct"].setPlaceholderText(tr("texte affiché sur la carte"))
                g.addWidget(r["ct"], n, col)
                col += 1
            for sym, tip, delta in (("▲", tr("Monter"), -1), ("▼", tr("Descendre"), 1)):
                b = QToolButton()
                b.setText(sym)
                b.setToolTip(tip)
                b.setEnabled(0 <= n + delta < len(self.rangees))
                b.clicked.connect(lambda _=False, i=n, d=delta: self.bouger(i, d))
                g.addWidget(b, n, col)
                col += 1
            b = QToolButton()
            b.setText("✕")
            b.setStyleSheet("QToolButton{color:#e04040;font-weight:bold;}")
            b.setToolTip(tr("Retirer ce choix (les cartes qui l'utilisent gardent leur valeur, sans effet)"))
            b.setEnabled(len(self.rangees) > self.minimum)
            b.clicked.connect(lambda _=False, i=n: self.retirer(i))
            g.addWidget(b, n, col)
        g.setColumnStretch(1, 1)
        if texte:
            g.setColumnStretch(0, 1)

    def bouger(self, i: int, d: int) -> None:
        self._lire_champs()
        self.rangees[i], self.rangees[i + d] = self.rangees[i + d], self.rangees[i]
        self._dessiner()

    def retirer(self, i: int) -> None:
        self._lire_champs()
        if len(self.rangees) > self.minimum:
            del self.rangees[i]
            self._dessiner()

    def ajouter(self) -> None:
        self._lire_champs()
        if self.genre == "image":
            from .dialogs.bibliotheque_styles import choisir_images
            if self._data is None:
                raise ValueError("EditeurChoix « image » : `data` est nécessaire (bibliothèque d'images)")
            for f in choisir_images(self._data, self, tr("Choisir des images"), multiple=True):
                self.rangees.append({"valeur": None, "libelle": Path(f).stem, "texte": "", "apercu": None, "fichier": f})
        else:
            self.rangees.append({"valeur": None, "libelle": tr("Nouveau choix"), "texte": tr("Nouveau choix"), "apercu": None, "fichier": None})
        self._dessiner()
