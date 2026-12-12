"""Éléments liés (sans interface) : une « liaison » réunit des éléments qui se déplacent ensemble en gardant leurs positions relatives.

Un élément appartient à au plus une liaison. Les éléments d'un type portent `liaison` dans leur instance (réglages : `liaisons` du type) ; les objets libres d'une
carte portent `liaison` (réglages : `liaisons` de la carte). Aucune position relative n'est enregistrée : un déplacement applique le même décalage à tous les membres de la
variante affichée, donc chaque variante garde ses propres positions. Option « rotation synchronisée » : tourner un membre fait tourner les autres autour de lui."""
from __future__ import annotations

import math


def membres(appartenance: dict, cle: str) -> list[str]:
    """Éléments du lien de `cle` (elle-même comprise), dans l'ordre de `appartenance` ; `[cle]` si elle n'est dans aucun lien."""
    lien = appartenance.get(cle)
    return [k for k, v in appartenance.items() if v == lien] if lien else [cle]


def nouvel_id(existants) -> str:
    """Premier identifiant « l1 », « l2 »… qui n'existe pas encore."""
    pris, n = set(existants), 1
    while f"l{n}" in pris:
        n += 1
    return f"l{n}"


def liens_orphelins(appartenance: dict) -> set[str]:
    """Liens qui n'ont plus qu'un membre (ou aucun) : ils n'ont plus de sens et se dissolvent."""
    nb: dict = {}
    for v in appartenance.values():
        nb[v] = nb.get(v, 0) + 1
    return {v for v, n in nb.items() if n < 2}


def normaliser_angle(a: float) -> float:
    return ((a + 180.0) % 360.0) - 180.0


def tourner_autour(x: float, y: float, pivot: tuple[float, float], angle: float) -> tuple[float, float]:
    """Point (x, y) tourné de `angle` degrés (sens des aiguilles d'une montre à l'écran) autour de `pivot`."""
    a = math.radians(angle)
    dx, dy = x - pivot[0], y - pivot[1]
    return pivot[0] + dx * math.cos(a) - dy * math.sin(a), pivot[1] + dx * math.sin(a) + dy * math.cos(a)


def positions_des_membres(depart: dict, cle: str, cible: tuple, rotation: bool, tournables) -> dict:
    """Nouvelle géométrie (cx, cy, rot) des AUTRES membres quand l'élément `cle` passe de sa géométrie de départ à `cible` = (cx, cy, rot).
    `depart` : {clé: (cx, cy, l, h, rot)} au début du geste (le calcul repart toujours de là : pas de dérive). `tournables` : clés qui acceptent une rotation.
    Déplacement : même décalage pour tous. Avec `rotation` et un angle changé : leurs positions tournent autour du centre de `cle`, et leur angle suit."""
    cx0, cy0, _w, _h, rot0 = depart[cle]
    dx, dy, dr = cible[0] - cx0, cible[1] - cy0, normaliser_angle(cible[2] - rot0)
    out = {}
    for k, (x, y, _l, _hh, r) in depart.items():
        if k == cle:
            continue
        if rotation and abs(dr) > 1e-9:
            nx, ny = tourner_autour(x, y, (cx0, cy0), dr)
            out[k] = (nx + dx, ny + dy, normaliser_angle(r + dr) if k in tournables else r)
        else:
            out[k] = (x + dx, y + dy, r)
    return out
