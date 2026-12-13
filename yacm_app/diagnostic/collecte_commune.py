"""Niveau A : ce que Python et Qt donnent sur tous les systèmes (aucune lecture propre à un système, aucun programme lancé)."""
from __future__ import annotations

import os
import platform
import threading
import time

from ..version import version


def systeme() -> dict:
    return {"systeme.os": f"{platform.system()} {platform.release()}".strip() or None, "systeme.build": platform.version() or None,
            "systeme.architecture": platform.machine() or None, "cpu.threads": os.cpu_count(),
            "python.version": platform.python_version(), "python.implementation": platform.python_implementation(),
            "python.architecture": platform.architecture()[0] or None}


def processus() -> dict:
    return {"processus.pid": os.getpid(), "processus.temps_cpu_s": round(time.process_time(), 1), "processus.threads_python": threading.active_count()}


def qt(app) -> dict:
    """Version, plateforme et variables d'environnement de Qt ; langue du système selon Qt."""
    from PySide6 import __version__ as pyside
    from PySide6.QtCore import QLocale, qVersion
    variables = {k: v for k, v in sorted(os.environ.items()) if k.startswith(("QT_", "QSG_"))}
    style = (app.style().name() or app.style().objectName()) if app.style() is not None else None
    return {"qt.version": qVersion(), "qt.pyside": pyside, "qt.plateforme": app.platformName(), "qt.style": style or None,
            "qt.variables": variables, "systeme.langue": QLocale.system().name()}


def ecrans(app) -> dict:
    """Un élément par écran : nom, résolution, échelle, fréquence (Hz), ppp, profondeur de couleur."""
    liste = []
    for s in app.screens():
        g = s.geometry()
        liste.append({"nom": s.name(), "largeur": g.width(), "hauteur": g.height(), "echelle": round(s.devicePixelRatio(), 2),
                      "hz": round(s.refreshRate(), 1), "ppp": round(s.logicalDotsPerInch()), "profondeur": s.depth()})
    return {"ecrans.liste": liste}


def fenetre(w) -> dict:
    """Taille, position, écran, échelle et état de la fenêtre principale."""
    g = w.geometry()
    ecran = w.screen()
    etat = "maximisee" if w.isMaximized() else "plein_ecran" if w.isFullScreen() else "reduite" if w.isMinimized() else "normale"
    return {"fenetre.taille": f"{g.width()}x{g.height()}", "fenetre.position": f"{g.x()},{g.y()}", "fenetre.ecran": ecran.name() if ecran else None,
            "fenetre.echelle": round(w.devicePixelRatioF(), 2), "fenetre.etat": etat}


def appli(ws=None) -> dict:
    pack = getattr(ws, "pack", None)
    manifest = getattr(pack, "manifest", None) or {}
    nom_pack = f"{pack.id} {manifest.get('version', '')}".strip() if pack is not None else None
    return {"appli.version": version(), "appli.pack": nom_pack, "appli.niveau_debug": os.environ.get("YACM_DEBUG_NIVEAU") or None}
