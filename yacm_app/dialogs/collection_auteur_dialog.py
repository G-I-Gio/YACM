"""Fenêtre des entrées d'une collection pour l'AUTEUR d'un pack installé : mêmes boutons que celle de l'utilisateur, mais on modifie le pack lui-même, sans droits."""
from __future__ import annotations

from yacm_engine import collections_auteur as ca
from yacm_engine.i18n import tr

from .collection_dialog import CollectionDialog

_UTILISATEUR = ("masquer", "restaurer", "adopter", "adopter_tout", "exporter", "importer")          # des notions de l'utilisateur, pas de l'auteur


class CollectionAuteurDialog(CollectionDialog):
    ops = ca

    def __init__(self, pack, cid: str, parent=None, utilisees=None):
        super().__init__(pack, cid, parent, utilisees)
        self.setWindowTitle(tr("Entrées du pack — collection « {n} »", n=pack.collection(cid)["nom"]))
        self.droits.setToolTip("")

    def _entrees(self) -> list[dict]:
        return [{**e, "origine": "pack", "modifie": False, "masque": False} for e in self.pack.collections_def[self.cid]["entrees"]]

    def _droits(self) -> dict:
        return {d: True for d in ("ajouter", "modifier", "masquer", "supprimer")}

    def _texte_droits(self) -> str:
        return tr("Vous modifiez le pack lui-même : réinstaller le pack remplacerait ces changements. Les droits de l'utilisateur se règlent dans « Réglages… ».")

    def _etat_boutons(self) -> None:
        super()._etat_boutons()
        for cle in _UTILISATEUR:
            if cle in self.boutons:
                self.boutons[cle].setVisible(False)
        self.boutons["supprimer"].setEnabled(self._entree() is not None)
        self.boutons["supprimer"].setToolTip("")

    @staticmethod
    def _aide(o: dict | None) -> str:
        return tr("Les cartes gardent la valeur choisie : changer une entrée du pack met à jour toutes les cartes qui l'utilisent.")
