"""Mesures de performance du mode « diagnostic » (`--debug=diagnostic`) : une ligne par image lente, cadence par seconde, retard de la boucle d'événements.

Hors de ce mode, tout est inerte (aucun minuteur, aucun chronomètre qui écrit). Seules les deux lignes « machine » et « écran » restent écrites à tous les
niveaux de debug. Tout passe par le journal `yacm.perf` (lignes INFO)."""
from __future__ import annotations

import inspect
import logging
import os
import platform
import time

_log = logging.getLogger("yacm.perf")
SEUIL_MS = 60.0                      # au-delà, une image (rendu + dessin) est journalisée
_dernier = {"t": 0.0}
_t0 = time.perf_counter()                            # approximation du lancement : le module est importé avec l'interface, avant la QApplication
_jalons: set = set()
SEUIL_ACTION_MS = 10.0                               # une action plus rapide n'est pas journalisée
_cadence: dict = {"t0": 0.0, "n": {}}                 # nom -> [appels, total ms, max ms] sur la seconde en cours


def actif() -> bool:
    """Vrai seulement dans le mode « diagnostic » (`debug.enable` pose `YACM_DIAG`)."""
    return os.environ.get("YACM_DIAG") == "1"


def _alimentation() -> str:
    from . import collecte
    return collecte.alimentation_courte()


def environnement(app) -> None:
    """Une ligne par écran + la machine, pour savoir où tourne le rendu (échelle d'affichage, fréquence, alimentation)."""
    try:
        from PySide6 import __version__ as pyside
        from PySide6.QtCore import qVersion
        _log.info("machine : %s · Python %s · PySide %s / Qt %s · %s cœurs · plateforme Qt %s · alimentation : %s",
                  platform.platform(), platform.python_version(), pyside, qVersion(), os.cpu_count(), app.platformName(), _alimentation())
        for s in app.screens():
            g = s.geometry()
            _log.info("écran %s : %dx%d · échelle %.2f · %.0f Hz · %.0f ppp", s.name(), g.width(), g.height(), s.devicePixelRatio(), s.refreshRate(), s.logicalDotsPerInch())
    except (ImportError, AttributeError, RuntimeError):
        _log.debug("environnement non relevé", exc_info=True)


def compter(nom: str, ms: float) -> None:
    """Cadence : compte un événement (durée en ms) ; toutes les secondes d'activité, une ligne résume appels/s, durée moyenne et max de chaque étape.
    Montre où le flux se raréfie pendant un glissement (souris → gestionnaire → rendu → dessin) et si la boucle d'événements prend du retard."""
    if not actif():
        return
    t = time.perf_counter()
    c = _cadence
    if not c["t0"]:
        c["t0"] = t
    s = c["n"].setdefault(nom, [0, 0.0, 0.0])
    s[0] += 1
    s[1] += ms
    s[2] = max(s[2], ms)
    if t - c["t0"] >= 1.0:
        duree = t - c["t0"]
        corps = " · ".join(f"{k} {v[0] / duree:.0f}/s (moy {v[1] / v[0]:.0f} ms, max {v[2]:.0f})" for k, v in c["n"].items())
        if any(k != "retard de la boucle" for k in c["n"]):
            _log.info("cadence : %s", corps)
        c["t0"], c["n"] = 0.0, {}


def surveiller(app) -> None:
    """Sonde de la boucle d'événements : un minuteur de 25 ms dont le retard (écart au délai prévu) est compté. Un retard élevé = l'interface est bloquée."""
    if not actif():
        return
    from PySide6.QtCore import QTimer
    dernier = [time.perf_counter()]

    def tic():
        t = time.perf_counter()
        compter("retard de la boucle", max(0.0, (t - dernier[0]) * 1000 - 25))
        dernier[0] = t
    app._sonde_boucle = QTimer(app, interval=25)
    app._sonde_boucle.timeout.connect(tic)
    app._sonde_boucle.start()


def mesure(nom: str):
    """Décorateur : journalise l'appel s'il dépasse le seuil (dessin d'un widget, par exemple)."""
    def deco(f):
        def enveloppe(self, *a, **k):
            if not actif():
                return f(self, *a, **k)
            t0 = time.perf_counter()
            try:
                return f(self, *a, **k)
            finally:
                ms = (time.perf_counter() - t0) * 1000
                jalon(f"première mesure « {nom} »")
                compter(nom, ms)
                image_lente(ms, etape=nom, zone=f"{self.width()}x{self.height()}", echelle_ecran=f"{self.devicePixelRatioF():.2f}")
        enveloppe.__name__ = f.__name__
        return enveloppe
    return deco


def image_lente(total_ms: float, **details) -> None:
    """Journalise une image trop lente (au plus 4 lignes par seconde), avec le détail des étapes en ms."""
    if total_ms < SEUIL_MS or not actif():
        return
    t = time.perf_counter()
    if t - _dernier["t"] < 0.25:
        return
    _dernier["t"] = t
    _log.info("image lente : %.0f ms · %s · alimentation : %s", total_ms, " · ".join(f"{k} {v}" for k, v in details.items()), _alimentation())


def jalon(nom: str) -> None:
    """Jalon de démarrage : « démarrage : nom · +X ms » (temps écoulé depuis l'import de l'interface). Chaque jalon n'est écrit qu'une fois."""
    if not actif() or nom in _jalons:
        return
    _jalons.add(nom)
    _log.info("démarrage : %s · +%.0f ms", nom, (time.perf_counter() - _t0) * 1000)


def action(nom: str):
    """Décorateur : durée d'une action de l'utilisateur (ouvrir, enregistrer, exporter…), journalisée quand elle dépasse `SEUIL_ACTION_MS`."""
    def deco(f):
        params = list(inspect.signature(f).parameters.values())
        acceptees = None if any(p.kind == p.VAR_POSITIONAL for p in params) else sum(p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) for p in params)

        def enveloppe(*a, **k):
            if acceptees is not None:
                a = a[:acceptees]                      # un signal Qt peut passer « coché » à un slot qui ne le prend pas : on l'écarte comme le ferait Qt
            if not actif():
                return f(*a, **k)
            t0 = time.perf_counter()
            try:
                return f(*a, **k)
            finally:
                ms = (time.perf_counter() - t0) * 1000
                if ms >= SEUIL_ACTION_MS:
                    _log.info("action : %s · %.0f ms · alimentation : %s", nom, ms, _alimentation())
        enveloppe.__name__ = f.__name__
        enveloppe.__doc__ = f.__doc__
        return enveloppe
    return deco
