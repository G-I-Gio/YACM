"""Icône de YACM : fenêtre et barre des tâches.

Les PNG (DATA/icone/png/yacm_<taille>.png) et l'ICO sont produits par tools/generer_icone.py à partir des SVG sources ;
Qt choisit la taille la plus proche (16 et 24 px : version simplifiée, plus lisible)."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent.parent / "DATA" / "icone"
TAILLES = (16, 24, 32, 48, 64, 128, 256)
TAILLES_PETITES = (16, 24)                      # tirées de yacm_petit.svg
IDENTIFIANT_WINDOWS = "YACM.CardMaker"


def declarer_application_windows() -> None:
    """Windows : donne à YACM son propre identifiant d'application. Sans lui, la barre des tâches regroupe la fenêtre sous « Python » (pythonw.exe) et en affiche l'icône. Sans effet ailleurs."""
    if sys.platform != "win32":
        return
    import ctypes
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(IDENTIFIANT_WINDOWS)
    except (AttributeError, OSError) as err:                                   # ancien Windows : l'icône de la fenêtre reste posée
        logging.getLogger("yacm").info("identifiant d'application Windows non posé : %s", err)


def icone_application():
    """QIcon à plusieurs tailles (vide si les fichiers manquent : l'application démarre quand même)."""
    from PySide6.QtGui import QIcon
    icone = QIcon()
    for t in TAILLES:
        fichier = DOSSIER / "png" / f"yacm_{t}.png"
        if fichier.is_file():
            icone.addFile(str(fichier))
    return icone
