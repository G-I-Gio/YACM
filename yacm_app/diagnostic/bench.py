"""Mini-benchmark à la demande (≈ 10 s) : rendu d'une carte et dessin d'une image plein écran, pour comparer des machines entre elles.

`mesurer` ne connaît ni Qt ni l'appli : on lui donne les deux gestes à chronométrer (testable avec des fonctions factices)."""
from __future__ import annotations

import statistics
import time
from collections.abc import Callable


def _chrono(geste: Callable[[], object], essais_max: int, duree_max_s: float, progression: Callable[[float], bool] | None, debut: float, total: float) -> list[float]:
    """Durées (ms) de `geste` répété jusqu'à `essais_max` fois ou `duree_max_s` secondes. `progression(fraction)` renvoie faux pour interrompre."""
    mesures = []
    fin = time.perf_counter() + duree_max_s
    while len(mesures) < essais_max and time.perf_counter() < fin:
        t0 = time.perf_counter()
        geste()
        mesures.append((time.perf_counter() - t0) * 1000)
        if progression is not None and progression(debut + len(mesures) / essais_max * total) is False:
            break
    return mesures


def mesurer(rendre: Callable[[], object], dessiner: Callable[[], object], zone: str | None = None, essais_max: int = 20, duree_max_s: float = 8.0,
            progression: Callable[[float], bool] | None = None) -> dict:
    """Valeurs « performances.* » : médiane et pire cas du rendu d'une carte, médiane du dessin plein écran. La première mesure de chaque geste est écartée
    (chargement des polices et des images), sauf s'il n'y en a qu'une."""
    annule = []

    def suivi(fraction: float) -> bool:
        suite = progression is None or progression(fraction) is not False
        if not suite:
            annule.append(True)
        return suite
    rendus = _chrono(rendre, essais_max, duree_max_s / 2, suivi, 0.0, 0.5)
    dessins = [] if annule else _chrono(dessiner, essais_max, duree_max_s / 2, suivi, 0.5, 0.5)

    def utiles(m):
        return m[1:] if len(m) > 1 else m
    ru, de = utiles(rendus), utiles(dessins)
    return {"performances.rendu_carte_ms": round(statistics.median(ru), 1) if ru else None, "performances.rendu_carte_max_ms": round(max(ru), 1) if ru else None,
            "performances.rendu_carte_essais": len(rendus), "performances.dessin_ms": round(statistics.median(de), 1) if de else None,
            "performances.dessin_zone": zone}
