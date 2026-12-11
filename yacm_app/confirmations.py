"""Confirmation d'un geste qui détruit ou remplace quelque chose. « Annuler » est le bouton par défaut (Entrée) et celui d'Échap : un coup de clavier distrait ne supprime
rien. Toute question posée avec `QMessageBox.question` donne son bouton par défaut (garde-fou : `tests/test_coherence_ui.py`)."""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox


def confirmer(parent, titre: str, texte: str) -> bool:
    """Vrai si l'utilisateur confirme (« Oui »). Défaut : « Annuler »."""
    return QMessageBox.question(parent, titre, texte, QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes
