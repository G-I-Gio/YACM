"""Mémoire de la taille et de la position des fenêtres : la fenêtre principale et chaque fenêtre de dialogue redimensionnable se rouvrent comme on les a laissées.

Les valeurs sont rangées dans `config.json` (clé « fenetres »). Une valeur qui ne tient plus sur aucun écran (écran débranché, résolution changée) est ignorée : la fenêtre
s'ouvre alors à sa taille d'origine."""
from __future__ import annotations

import logging
from PySide6.QtCore import QEvent, QObject, QPoint, QRect
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QColorDialog, QDialog, QFileDialog, QInputDialog, QMessageBox, QProgressDialog, QWidget

CLE = "fenetres"
_EXCLUS = (QMessageBox, QInputDialog, QColorDialog, QFileDialog, QProgressDialog)       # fenêtres système ou sans réglage de taille : on ne les suit pas


def _ecran_de(centre: QPoint):
    for e in QGuiApplication.screens():
        if e.availableGeometry().contains(centre):
            return e
    return None


def lire(data, nom: str) -> dict | None:
    """La géométrie mémorisée de `nom`, ou None (rien de mémorisé, ou valeurs inutilisables)."""
    g = (data.config().get(CLE) or {}).get(nom)
    if not isinstance(g, dict) or not all(isinstance(g.get(k), int) for k in ("x", "y", "w", "h")) or g["w"] < 100 or g["h"] < 80:
        return None
    return g


def restaurer(fen: QWidget, data, nom: str) -> bool:
    """Remet la taille (et la position, si elle tombe sur un écran existant) mémorisées ; renvoie True si quelque chose a été restauré."""
    g = lire(data, nom)
    if g is None:
        return False
    rect = QRect(g["x"], g["y"], g["w"], g["h"])
    ecran = _ecran_de(rect.center())
    if ecran is None:                                                       # l'écran d'alors n'existe plus : taille seulement, bornée à l'écran principal
        libre = QGuiApplication.primaryScreen().availableGeometry()
        fen.resize(min(g["w"], libre.width()), min(g["h"], libre.height()))
        return True
    libre = ecran.availableGeometry()
    rect.setWidth(min(rect.width(), libre.width()))
    rect.setHeight(min(rect.height(), libre.height()))
    rect.moveTo(max(libre.left(), min(rect.x(), libre.right() - rect.width() + 1)), max(libre.top(), min(rect.y(), libre.bottom() - rect.height() + 1)))
    fen.setGeometry(rect)
    if g.get("max"):
        fen.setWindowState(fen.windowState() | fen.windowState().WindowMaximized)
    return True


def memoriser(fen: QWidget, data, nom: str) -> None:
    """Note la géométrie de `fen` (hors réduction) ; n'écrit le fichier que si elle a changé."""
    if fen.isMinimized():
        return
    maxi = fen.isMaximized()
    r = fen.normalGeometry() if maxi else fen.geometry()
    nouveau = {"x": r.x(), "y": r.y(), "w": r.width(), "h": r.height(), "max": maxi}
    tout = dict(data.config().get(CLE) or {})
    if tout.get(nom) != nouveau:
        tout[nom] = nouveau
        data.set_config(CLE, tout)


class MemoireGeometrie(QObject):
    """Filtre d'événements de l'application : restaure à l'ouverture et mémorise à la fermeture de chaque dialogue redimensionnable, sous le nom de sa classe."""

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data

    @staticmethod
    def suivi(obj) -> bool:
        return isinstance(obj, QDialog) and not isinstance(obj, _EXCLUS) and obj.isWindow() and obj.minimumSize() != obj.maximumSize()

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t in (QEvent.Show, QEvent.Hide) and self.suivi(obj) and not ev.spontaneous():
            try:
                (restaurer if t == QEvent.Show else memoriser)(obj, self.data, type(obj).__name__)
            except (RuntimeError, OSError, ValueError, TypeError) as exc:             # une géométrie illisible ne doit jamais gêner l'ouverture d'une fenêtre
                logging.getLogger(__name__).warning("%s", repr((type(obj).__name__, exc)))
        return False
