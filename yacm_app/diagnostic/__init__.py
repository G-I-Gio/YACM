"""Diagnostic : collecte des informations de la machine et mesures de performance, pour comprendre des problèmes qui dépendent du matériel.

- niveau « normal » du debug : seulement les lignes « machine » et « écran » (`perf.environnement`) ;
- niveau « diagnostic » (`--debug=diagnostic`, option 5 de LANCER_DEBUG.bat) : en plus, le rapport système complet (`rapport`), les indicateurs de performance
  (`perf`) et, une fois la fenêtre principale affichée, les sections « fenêtre » et « application ».

Collecte en lecture seule : le mode ne modifie jamais le système de l'utilisateur."""
from __future__ import annotations

import logging

import os

from . import commandes, consentement, echantillonneur, perf, rapport

_log = logging.getLogger("yacm.diagnostic")
_ATTENTE_MAX = 180                           # secondes d'attente de la fenêtre principale (choix du pack, etc.) avant d'abandonner


def _ecrire(titre: str, donnees: dict) -> None:
    _log.info("%s\n%s", titre, rapport.en_texte(donnees))


def _consentir(ws) -> list[dict] | None:
    """Pose la question des commandes externes avant la fenêtre principale ; leurs résultats, ou `None` si l'utilisateur annule le mode."""
    from .dialogues import demander_consentement
    choix = consentement.obtenir(ws, lambda prevues: demander_consentement(None, prevues))
    if choix == "annule":
        return None
    return commandes.executer(choix == "autorise")


def demarrer(app, ws=None) -> None:
    """À appeler une fois la QApplication prête, la langue choisie et le thème posé (la fenêtre de consentement en a besoin)."""
    perf.environnement(app)
    if not perf.actif():
        return
    perf.jalon("langue et thème prêts")
    resultats = _consentir(ws)
    perf.jalon("consentement traité")
    if resultats is None:
        os.environ["YACM_DIAG"] = "0"                    # annulé : on quitte le mode diagnostic, l'appli démarre normalement
        _log.info("mode diagnostic annulé par l'utilisateur")
        return
    donnees = rapport.construire(app, commandes=resultats)
    _ecrire("diagnostic système", {s: v for s, v in donnees.items() if s not in ("fenetre", "appli")})
    perf.surveiller(app)
    _echantillonner(app)
    _attendre_fenetre(app)


def _echantillonner(app) -> None:
    """Un échantillon toutes les quelques secondes, un bilan à la fermeture."""
    app._echantillonneur = e = echantillonneur.Echantillonneur(app, lambda: echantillonneur.lire_systeme(lambda: _fenetre_principale(app)))
    app.aboutToQuit.connect(lambda: (e.arreter(), _log.info("%s", e.bilan())))
    e.demarrer()


def _fenetre_principale(app):
    return next((w for w in app.topLevelWidgets() if type(w).__name__ == "MainWindow" and w.isVisible()), None)


def _attendre_fenetre(app) -> None:
    """Quand la fenêtre principale est visible, écrit les sections « fenêtre » et « application » (avec le pack ouvert), une seule fois."""
    from PySide6.QtCore import QTimer
    essais = [0]

    def sonde():
        essais[0] += 1
        w = _fenetre_principale(app)
        if w is None and essais[0] < _ATTENTE_MAX:
            return
        app._sonde_fenetre.stop()
        if w is not None:
            perf.jalon("fenêtre principale visible")
            donnees = rapport.construire(app, fenetre=w, ws=getattr(w, "data", None), sections=["fenetre", "appli"])
            _ecrire("diagnostic fenêtre", donnees)
    app._sonde_fenetre = QTimer(app, interval=1000)
    app._sonde_fenetre.timeout.connect(sonde)
    app._sonde_fenetre.start()
