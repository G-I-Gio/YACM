"""Collecte du diagnostic : assemble le niveau A (commun) et le niveau B du système courant (Windows, Linux ; macOS : niveau A seulement).

Chaque collecteur est protégé : une lecture qui échoue n'arrête rien, la valeur reste « indisponible ». Rien n'est modifié sur le système."""
from __future__ import annotations

import ctypes
import logging
import site
import sys

from ..version import ROOT
from . import analyse, collecte_commune as commun

_log = logging.getLogger("yacm.diagnostic")
ERREURS = (OSError, ValueError, AttributeError, ImportError, TypeError, KeyError, IndexError, ctypes.ArgumentError)


def module_systeme():
    """Module du niveau B pour ce système, ou `None` (macOS et autres : niveau A seulement)."""
    if sys.platform == "win32":
        from . import collecte_windows
        return collecte_windows
    if sys.platform.startswith("linux"):
        from . import collecte_linux
        return collecte_linux
    return None


def _proteger(f, *args) -> dict:
    try:
        return f(*args) or {}
    except ERREURS:
        _log.debug("collecte %s impossible", getattr(f, "__name__", f), exc_info=True)
        return {}


def _exclusions(mod) -> list[str]:
    base = list(mod.exclusions()) if mod is not None else []
    try:
        base.append(site.getusersitepackages())
    except (AttributeError, OSError):
        _log.debug("dossier utilisateur de Python inconnu", exc_info=True)
    return base + [sys.base_prefix, sys.prefix, str(ROOT)]


def _appliquer_commandes(plat: dict, resultats: list[dict] | None) -> None:
    """Enrichit la collecte avec la sortie des commandes lancées (noms des cartes graphiques, nom du plan d'alimentation) et note ce qui a tourné."""
    for r in resultats or []:
        if r["etat"] != "lancee":
            continue
        if r["id"] == "lspci":
            analyse.appliquer_noms_gpu(plat.get("gpu.cartes") or [], analyse.lspci_gpus(r["sortie"]))
        elif r["id"] == "powercfg":
            plat["alimentation.plan_nom"] = analyse.nom_plan_powercfg(r["sortie"])
    plat["consentement.commandes"] = [{k: r[k] for k in ("id", "ligne", "etat", "duree_ms")} for r in resultats or []]


def collecter(app, fenetre=None, ws=None, commandes: list[dict] | None = None, mesures: dict | None = None) -> dict:
    """Dictionnaire plat « section.cle » -> valeur (voir `schema`). La fenêtre et le pack ne sont relevés que si on les fournit ;
    `commandes` : résultats des commandes externes déjà lancées (voir `commandes.executer`) ; `mesures` : valeurs « performances.* » déjà mesurées."""
    mod = module_systeme()
    plat: dict = {}
    parties = [(commun.systeme,), (commun.processus,), (commun.qt, app), (commun.ecrans, app), (commun.appli, ws)]
    if fenetre is not None:
        parties.append((commun.fenetre, fenetre))
    for f, *args in parties:
        plat.update(_proteger(f, *args))
    plat["systeme.collecte_detaillee"] = mod is not None
    for f in (mod.COLLECTEURS if mod is not None else ()):
        plat.update(_proteger(f))
    modules = plat.pop("_modules", None)
    if modules is not None:
        plat["processus.modules_total"] = len(modules)
        plat["processus.modules_etrangers"] = analyse.modules_etrangers(modules, _exclusions(mod))
    _appliquer_commandes(plat, commandes)
    plat.update(mesures or {})
    plat["alimentation.bridage"] = analyse.bridage(plat)
    return plat


def alimentation_courte() -> str:
    """« batterie, charge 95 %, économiseur non » : une ligne pour les journaux de lenteur (« inconnue » si le système ne la donne pas)."""
    mod = module_systeme()
    plat = _proteger(mod.alimentation) if mod is not None else {}
    if not plat.get("alimentation.source"):
        return "inconnue"
    charge = plat.get("alimentation.charge_pct")
    eco = plat.get("alimentation.economiseur")
    return plat["alimentation.source"] + (f", charge {charge} %" if charge is not None else "") + ("" if eco is None else f", économiseur {'oui' if eco else 'non'}")
