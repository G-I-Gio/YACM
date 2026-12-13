"""Échantillonneur du mode « diagnostic » : toutes les quelques secondes, une ligne d'état (alimentation, mémoire, charge du processus, écran de la fenêtre),
et une ligne « changement » dès qu'un réglage suivi bouge (secteur ↔ batterie, plan d'alimentation, écran ou échelle de la fenêtre…).
C'est ce qui permet de relier une lenteur à un événement (« la fenêtre est passée sur l'écran 4K à 14:03:12 », « on a débranché »).

Les lectures sont celles du rapport (`collecte_*`), en lecture seule ; `lire` est injectable pour les tests."""
from __future__ import annotations

import logging
import sys
import time
from collections.abc import Callable

from . import collecte, collecte_commune as commun

_log = logging.getLogger("yacm.echantillon")
INTERVALLE_MS = 5000
LECTURE_LENTE_MS = 30.0                       # au-delà, le détail par collecteur est écrit : l'échantillonneur ne doit pas peser
SUIVIS = ("alimentation.source", "alimentation.economiseur", "alimentation.plan", "alimentation.mode", "cpu.gouverneur", "fenetre.ecran", "fenetre.echelle",
          "fenetre.etat", "processus.mode_efficacite")


def _valeur(v) -> str:
    return "?" if v is None else "oui" if v is True else "non" if v is False else str(v)


def changements(avant: dict, apres: dict) -> list[str]:
    """Une ligne par réglage suivi qui a changé entre deux échantillons. Une valeur inconnue (lecture ratée) n'est pas un changement."""
    lignes = []
    for cle in SUIVIS:
        a, b = avant.get(cle), apres.get(cle)
        if a is not None and b is not None and a != b:
            lignes.append(f"{cle} : {_valeur(a)} → {_valeur(b)}")
    return lignes


def charge_cpu(avant_s: float | None, apres_s: float | None, intervalle_s: float) -> float | None:
    """Part d'un cœur utilisée par YACM entre deux échantillons, en % (`None` si inconnue)."""
    if avant_s is None or apres_s is None or intervalle_s <= 0:
        return None
    return max(0.0, (apres_s - avant_s) / intervalle_s * 100)


def resume(e: dict, cpu_pct: float | None, lecture_ms: float) -> str:
    """La ligne d'état : peu de champs, les mêmes à chaque fois, pour pouvoir les parcourir à l'œil."""
    morceaux = [_valeur(e.get("alimentation.source")) + (f" {e['alimentation.charge_pct']} %" if e.get("alimentation.charge_pct") is not None else ""),
                f"mémoire libre {_valeur(e.get('memoire.disponible_mo'))} Mo", f"YACM {_valeur(e.get('processus.memoire_mo'))} Mo",
                "CPU " + ("?" if cpu_pct is None else f"{cpu_pct:.0f} %"), f"fenêtre {_valeur(e.get('fenetre.ecran'))} ×{_valeur(e.get('fenetre.echelle'))} {_valeur(e.get('fenetre.etat'))}"]
    if e.get("cpu.frequence_mhz") is not None:
        morceaux.append(f"{e['cpu.frequence_mhz']} MHz")
    return " · ".join(morceaux) + f" · lecture {lecture_ms:.0f} ms"


_lectures = [0]
_dernier_mode: dict = {}
MODE_TOUS_LES = 6                                   # le « mode d'alimentation » de Windows coûte ≈ 70 ms : relu un échantillon sur six seulement


def _alimentation(mod) -> list:
    """Collecteurs d'alimentation : sous Windows, la source et le plan à chaque fois, le mode une fois sur `MODE_TOUS_LES` (sa dernière valeur sinon)."""
    if not hasattr(mod, "alimentation_mode"):
        return [mod.alimentation]
    _lectures[0] += 1
    if _lectures[0] % MODE_TOUS_LES == 1 or not _dernier_mode:
        def alimentation_mode() -> dict:
            _dernier_mode.update(mod.alimentation_mode())
            return dict(_dernier_mode)
        return [mod.alimentation_source, mod.alimentation_plan, alimentation_mode]

    def alimentation_mode_memorise() -> dict:
        return dict(_dernier_mode)
    return [mod.alimentation_source, mod.alimentation_plan, alimentation_mode_memorise]


def lire_systeme(fenetre: Callable[[], object | None]) -> dict:
    """Valeurs d'un échantillon : alimentation, mémoire, processus, et — sous Linux — fréquence du processeur ; la fenêtre principale si elle existe."""
    mod = collecte.module_systeme()
    plat: dict = {}
    parties = [commun.processus]
    if mod is not None:
        parties += _alimentation(mod) + [mod.memoire, mod.processus_leger] + ([mod.processeur] if sys.platform.startswith("linux") else [])
    w = fenetre()
    if w is not None:
        parties.append((commun.fenetre, w))
    durees = {}
    for f, *args in ((p,) if not isinstance(p, tuple) else p for p in parties):
        t0 = time.perf_counter()
        plat.update(collecte._proteger(f, *args))
        durees[f.__name__] = (time.perf_counter() - t0) * 1000
    plat.pop("_modules", None)
    plat["_durees"] = durees
    return plat


class Echantillonneur:
    """Minuteur Qt qui écrit `échantillon : …` et `changement : …` dans le journal `yacm.echantillon`."""

    def __init__(self, parent, lire: Callable[[], dict], intervalle_ms: int = INTERVALLE_MS):
        from PySide6.QtCore import QTimer
        self.lire = lire
        self.precedent: dict | None = None
        self.t_precedent = 0.0
        self.nb = 0
        self.nb_changements = 0
        self.debut = time.perf_counter()
        self.minuteur = QTimer(parent, interval=intervalle_ms)
        self.minuteur.timeout.connect(self.tic)

    def demarrer(self) -> None:
        self.minuteur.start()
        self.tic()

    def arreter(self) -> None:
        self.minuteur.stop()

    def tic(self) -> None:
        t0 = time.perf_counter()
        e = self.lire()
        t1 = time.perf_counter()
        durees = e.pop("_durees", {})
        if (t1 - t0) * 1000 > LECTURE_LENTE_MS:
            _log.info("lecture lente : %s", " · ".join(f"{k} {v:.0f} ms" for k, v in sorted(durees.items(), key=lambda kv: -kv[1])))
        cpu = None
        if self.precedent is not None:
            cpu = charge_cpu(self.precedent.get("processus.temps_cpu_s"), e.get("processus.temps_cpu_s"), t1 - self.t_precedent)
            for ligne in changements(self.precedent, e):
                self.nb_changements += 1
                _log.info("changement : %s · alimentation : %s", ligne, _valeur(e.get("alimentation.source")))
        _log.info("échantillon : %s", resume(e, cpu, (t1 - t0) * 1000))
        self.precedent, self.t_precedent = e, t1
        self.nb += 1

    def bilan(self) -> str:
        return f"fin de session : {time.perf_counter() - self.debut:.0f} s · {self.nb} échantillons · {self.nb_changements} changement(s) de réglage"
