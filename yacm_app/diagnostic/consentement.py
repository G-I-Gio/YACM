"""Consentement aux commandes externes : qui décide, et ce qui est mémorisé (sans interface : la fenêtre est dans `consentement_ui`).

- le choix est « autorise » ou « refuse » (« annule » n'est jamais mémorisé) ;
- il vaut pour toute la session une fois donné (l'export du menu Aide ne repose pas la question) ;
- s'il est mémorisé (case à cocher), il est écrit dans la configuration avec l'empreinte de la liste des commandes : si la liste change, on redemande."""
from __future__ import annotations

from collections.abc import Callable

from . import commandes as C

CLE_CONFIG = "diagnostic_commandes"
CHOIX = ("autorise", "refuse")
_session: dict = {"choix": None}


def oublier_session() -> None:
    _session["choix"] = None


def choix_session() -> str | None:
    return _session["choix"]


def poser_session(choix: str | None) -> None:
    _session["choix"] = choix if choix in CHOIX else None


def memorise(config: dict, empreinte: str) -> str | None:
    """Choix mémorisé pour cette liste de commandes (`None` si rien n'est mémorisé ou si la liste a changé depuis)."""
    valeur = config.get(CLE_CONFIG)
    if isinstance(valeur, dict) and valeur.get("empreinte") == empreinte and valeur.get("choix") in CHOIX:
        return valeur["choix"]
    return None


def memoriser(ws, choix: str, empreinte: str) -> None:
    if ws is not None and choix in CHOIX:
        ws.set_config(CLE_CONFIG, {"choix": choix, "empreinte": empreinte})


def obtenir(ws, demander: Callable[[list], tuple[str, bool]], plateforme: str | None = None) -> str:
    """Choix pour cette session : « autorise », « refuse » ou « annule ». Rien à demander (aucune commande pour ce système) : « autorise » sans question.
    Sinon : choix de la session, sinon choix mémorisé, sinon `demander(commandes)` -> (choix, mémoriser)."""
    prevues = C.applicables(plateforme)
    if not prevues:
        return "autorise"
    if choix_session():
        return choix_session()
    empreinte = C.empreinte(prevues)
    config = ws.config() if ws is not None else {}
    choix = memorise(config, empreinte)
    if choix is None:
        choix, retenir = demander(prevues)
        if choix in CHOIX and retenir:
            memoriser(ws, choix, empreinte)
    poser_session(choix)
    return choix if choix in CHOIX else "annule"
