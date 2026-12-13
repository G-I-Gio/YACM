"""Mode debug (LANCER_DEBUG.bat / `python APP.py --debug`) : tout part dans la console (stderr) et dans USERDATA/debug.log, selon le niveau choisi
(`--debug=erreurs|normal|detail|tout|diagnostic`, `normal` par défaut ; voir `NIVEAUX`). Le niveau `diagnostic` est un `normal` qui ajoute la
collecte système et les indicateurs de performance (voir `yacm_app/diagnostic`).

- exceptions non rattrapées (principale, threads, slots Qt) avec leur trace complète ;
- exceptions rattrapées par l'appli (journal « yacm » : chaque « except … as exc » écrit sa trace) ;
- messages de Qt (debug, info, avertissements, erreurs, toutes catégories sauf `qt.text.emojisegmenter` et `qt.text.font.cmap`,
  qui produisent ~100 000 lignes sans intérêt à chaque rendu) ;
- avertissements Python, plantages natifs (faulthandler), journal détaillé des actions du Workspace (ouvertures, sessions, enregistrements).
"""
from __future__ import annotations

import faulthandler
import logging
import os
import sys
import threading
import time
import traceback
import warnings
from pathlib import Path

log = logging.getLogger("yacm")


TAILLE_MAX_JOURNAL = 5 * 1024 * 1024          # au-delà, debug.log devient debug.log.1 (puis .2) : trois fichiers au plus
COPIES_JOURNAL = 2


def tourner_journal(path: Path, copies: int = COPIES_JOURNAL) -> None:
    """debug.log -> debug.log.1 -> debug.log.2 (le plus ancien est supprimé). Ne lève jamais d'exception."""
    try:
        path = Path(path)
        for i in range(copies, 0, -1):
            src = path if i == 1 else path.with_name(f"{path.name}.{i - 1}")
            dst = path.with_name(f"{path.name}.{i}")
            if src.exists():
                dst.unlink(missing_ok=True)
                src.replace(dst)
    except OSError:
        pass


class _Journal:
    """Fichier de journal qui tourne quand il dépasse `TAILLE_MAX_JOURNAL` (une session « tout » écrit des dizaines de Mo)."""

    def __init__(self, path: Path, taille_max: int | None = None):
        self.path = Path(path)
        self.taille_max = taille_max or TAILLE_MAX_JOURNAL
        if self.path.exists() and self.path.stat().st_size > self.taille_max:
            tourner_journal(self.path)
        self.fh = open(self.path, "a", encoding="utf-8", buffering=1)
        self.taille = self.fh.tell()

    def write(self, data):
        self.fh.write(data)
        self.taille += len(data.encode("utf-8", "replace"))
        if self.taille > self.taille_max:
            self.fh.close()
            tourner_journal(self.path)
            self.fh = open(self.path, "a", encoding="utf-8", buffering=1)
            self.taille = 0
        return len(data)

    def flush(self):
        self.fh.flush()


class _Tee:
    """Écrit sur le flux d'origine ET dans le fichier de log."""

    def __init__(self, *streams):
        self.streams = [s for s in streams if s is not None]

    def write(self, data):
        for s in self.streams:
            try:
                s.write(data)
                s.flush()
            except (OSError, ValueError, AttributeError):             # flux fermé ou absent : on n'écrit pas dans le journal depuis le journal
                pass
        return len(data)

    def flush(self):
        for s in self.streams:
            try:
                s.flush()
            except (OSError, ValueError, AttributeError):
                pass

    def isatty(self):
        return False


NIVEAUX = ("erreurs", "normal", "detail", "tout", "diagnostic")
_BRUIT = "qt.text.emojisegmenter=false;qt.text.font.cmap=false"           # ~100 000 lignes par rendu de texte
_BRUIT_SOURIS = ("qt.pointer.*=false;qt.widgets.painting=false;qt.qpa.input*=false;qt.qpa.events=false;qt.qpa.mouse=false;"
                 "qt.qpa.xcb.xinput*=false;qt.qpa.xcb.*=false;qt.gui.shortcutmap=false;qt.widgets.gestures=false;"
                 "qt.qpa.windows.*=false;qt.qpa.wm=false;qt.qpa.backingstore=false;qt.qpa.fonts=false")
RULES = {                                  # QT_LOGGING_RULES de chaque niveau
    "erreurs": "*.debug=false;*.info=false;*.warning=false",
    "normal": "*.debug=false;*.info=false;*.warning=true",
    "detail": "*.debug=true;*.info=true;*.warning=true;" + _BRUIT + ";" + _BRUIT_SOURIS + ";qt.text.*=false",
    "tout": "*.debug=true;*.info=true;*.warning=true;" + _BRUIT,
    "diagnostic": "*.debug=false;*.info=false;*.warning=true",          # comme « normal » : les messages Qt détaillés fausseraient les mesures
}
_PY = {"erreurs": logging.ERROR, "normal": logging.INFO, "detail": logging.DEBUG, "tout": logging.DEBUG, "diagnostic": logging.INFO}


_journal_actif: list = [None]


def chemin_journal() -> Path | None:
    """Fichier de journal de cette session (`None` si YACM n'a pas été lancé en mode debug avec un fichier)."""
    return _journal_actif[0]


def _poser_environnement(niveau: str) -> None:
    os.environ["QT_LOGGING_RULES"] = RULES[niveau]
    os.environ["YACM_DEBUG"] = "1"
    os.environ["YACM_DEBUG_NIVEAU"] = niveau
    os.environ["YACM_DIAG"] = "1" if niveau == "diagnostic" else "0"           # active les indicateurs de performance (`diagnostic.perf`)


def enable(log_file: Path | None = None, niveau: str = "normal") -> Path | None:
    """À appeler AVANT de créer la QApplication.
    niveau : « erreurs » (exceptions, plantages), « normal » (+ avertissements et actions de l'appli),
             « detail » (+ messages de debug de Qt sans le bruit souris / texte), « tout » (tout, y compris la souris),
             « diagnostic » (comme « normal » + collecte système et indicateurs de performance)."""
    niveau = niveau if niveau in NIVEAUX else "normal"
    path = None
    if log_file is not None:
        log_file = Path(log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = _Journal(log_file)
        fh.write(f"\n===== YACM debug — {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n")
        sys.stderr = _Tee(sys.__stderr__, fh)
        sys.stdout = _Tee(sys.__stdout__, fh)
        path = _journal_actif[0] = log_file
    _poser_environnement(niveau)
    logging.basicConfig(level=_PY[niveau], stream=sys.stderr, force=True,
                        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S")
    logging.captureWarnings(True)
    warnings.simplefilter("always" if niveau != "erreurs" else "ignore")
    try:
        faulthandler.enable(file=sys.stderr, all_threads=True)
    except (AttributeError, OSError, RuntimeError, ValueError):       # pas de vrai fichier d'erreur (appli sans console)
        pass

    def excepthook(t, v, tb):
        sys.stderr.write("\n[EXCEPTION NON RATTRAPÉE]\n" + "".join(traceback.format_exception(t, v, tb)))

    sys.excepthook = excepthook
    threading.excepthook = lambda a: excepthook(a.exc_type, a.exc_value, a.exc_traceback)

    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler
        names = {QtMsgType.QtDebugMsg: "DEBUG", QtMsgType.QtInfoMsg: "INFO", QtMsgType.QtWarningMsg: "WARNING",
                 QtMsgType.QtCriticalMsg: "CRITICAL", QtMsgType.QtFatalMsg: "FATAL"}

        def handler(mode, ctx, msg):
            if niveau == "erreurs" and mode not in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
                return
            if niveau != "tout" and "Registering dynamic slot" in msg:
                return
            cat = getattr(ctx, "category", "") or ""
            where = f" ({ctx.file}:{ctx.line})" if getattr(ctx, "file", None) else ""
            sys.stderr.write(f"[Qt {names.get(mode, mode)}] {cat}: {msg}{where}\n")

        qInstallMessageHandler(handler)
    except Exception as exc:                                  # pragma: no cover
        sys.stderr.write(f"[debug] gestionnaire de messages Qt indisponible : {exc}\n")
    sys.stderr.write(f"[debug] niveau « {niveau} »" + (f" — journal : {path}" if path else "") + "\n")
    return path
