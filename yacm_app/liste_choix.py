"""Choix d'un élément du type (texte prédéfini, image au choix) dans la fenêtre de réglage : l'éditeur de la liste (`editeur_choix.py`) et le choix « Autre… »."""
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QWidget

from .editeur_choix import EditeurChoix
from yacm_engine.i18n import tr


class ChoixTexteLibre(QWidget):
    """Une case et le nom du choix « Autre… » (texte à saisir, ou image à choisir) ; `nom()` est vide quand la case est décochée."""

    def __init__(self, nom_actuel: str | None, parent=None, image: bool = False):
        super().__init__(parent)
        self._avant = nom_actuel or ""
        self.case = QCheckBox(tr("Proposer un choix « Autre » (image à choisir), nommé :") if image else tr("Proposer un choix « Autre » (texte à saisir), nommé :"))
        self.case.setChecked(nom_actuel is not None)
        self.champ = QLineEdit(nom_actuel or tr("Autre…"))
        self.champ.setEnabled(nom_actuel is not None)
        self.case.toggled.connect(self.champ.setEnabled)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.case)
        lay.addWidget(self.champ, 1)

    def nom(self) -> str:
        return self.champ.text().strip() if self.case.isChecked() else ""

    def change(self) -> bool:
        return self.nom() != self._avant


class ListeChoixMixin:
    """Partie « choix » de `ElementDialog` : attend `self._genre`, `self.editeur_choix` (ou None) et `self.reglages`."""

    def _section_liste(self, lay, info) -> None:
        """La liste des choix (éditeur partagé avec la fenêtre d'ajout), puis le choix « Autre… »."""
        self._genre = (info.get("choix") or {}).get("genre")
        self.editeur_choix = self.texte_libre = self.gestion = None
        if (info.get("choix") or {}).get("collection"):
            self._section_collection(lay, info["choix"])
        elif info.get("choix"):
            lay.addWidget(QLabel(tr("Choix de la liste (nom affiché dans la liste) :")))
            self.editeur_choix = EditeurChoix(self._genre, info["choix"]["options"], hauteur_max=340, data=getattr(self, "_data", None))
            lay.addWidget(self.editeur_choix)
            self.texte_libre = ChoixTexteLibre(info["choix"].get("libre"), image=self._genre == "image")
            lay.addWidget(self.texte_libre)

    def _section_collection(self, lay, choix) -> None:
        """Liste fournie par une collection : on dit d'où elle vient, avec un bouton pour la gérer (ses choix ne se modifient pas ici)."""
        col = choix["collection"]
        if col.get("manquante"):
            texte = tr("Liste fournie par la collection « {c} », absente de ce pack.", c=col["nom"])
        else:
            texte = tr("Liste fournie par la collection « {c} » ({n} choix proposés). Ses choix se gèrent dans la collection, partagée avec les autres éléments qui l'utilisent.", c=col["nom"], n=len(choix["options"]))
        info = QLabel(texte)
        info.setWordWrap(True)
        lay.addWidget(info)
        if col.get("peut_gerer"):
            b = QPushButton(tr("Gérer la collection…"))
            b.clicked.connect(lambda: self._gerer_collection(col["id"]))
            lay.addWidget(b)
            self.gestion = QCheckBox(tr("Autoriser l'utilisateur à gérer la collection depuis la carte (bouton « … »)"))
            self.gestion.setChecked(col.get("gestion", True))
            self.gestion.setToolTip(tr("Décoché : le bouton « … » n'apparaît pas sur la carte. Les droits de la collection (ajouter, modifier…) se règlent dans le pack."))
            lay.addWidget(self.gestion)
        if not col.get("manquante"):
            self.texte_libre = ChoixTexteLibre(choix["libre"], image=self._genre == "image")             # « Autre… » de cet élément (celui de la collection par défaut)
            lay.addWidget(self.texte_libre)

    def _gerer_collection(self, cid: str) -> None:
        from .dialogs.collection_dialog import CollectionDialog
        data = getattr(self.parent(), "data", None)                          # la fenêtre principale
        if data is not None:
            CollectionDialog(data.pack, cid, self, data=data).exec()

    def _lire_choix(self) -> bool:
        """Range dans `reglages` la liste des choix, le choix « Autre… » et l'autorisation de gérer la collection ; faux (avec un message) si un choix n'a pas de nom."""
        if self.gestion is not None and self.gestion.isChecked() != self._info["choix"]["collection"].get("gestion", True):
            self.reglages["gestion_collection"] = self.gestion.isChecked()
        if self.editeur_choix is None:
            if self.texte_libre is not None and self.texte_libre.change():
                self.reglages["autre_collection"] = self.texte_libre.nom()
            return True
        if not self.editeur_choix.noms_valides():
            QMessageBox.warning(self, tr("Réglages de l'élément"), tr("Chaque choix doit avoir un nom."))
            return False
        if self.editeur_choix.modifiee():
            self.reglages["choix_liste"] = self.editeur_choix.liste_reglage()
        if self.texte_libre is not None and self.texte_libre.change():
            self.reglages["image_libre" if self._genre == "image" else "texte_libre"] = self.texte_libre.nom()
        return True
