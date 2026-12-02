"""Un seul endroit pour montrer une erreur à l'utilisateur : message dans une fenêtre, trace dans le journal."""
import logging

from PySide6.QtWidgets import QMessageBox

_log = logging.getLogger("yacm")


def afficher_erreur(parent, titre: str, erreur) -> None:
    """Fenêtre d'avertissement avec le texte de l'erreur (déjà écrit pour l'utilisateur) ; l'erreur est aussi dans le journal."""
    _log.warning("%s : %s", titre, erreur)
    QMessageBox.warning(parent, titre, str(erreur))
