"""Modifier les repères d'un dégradé (sans Qt) : couleurs en `#rrggbb`, outils (inverser, répartir, miroir, dupliquer) et historique annuler / rétablir.
Un repère est `{"pos": 0 à 1, "couleur": "#rrggbb"}` ; les fonctions modifient la liste donnée sur place et ne plantent pas sur une valeur bizarre."""
from __future__ import annotations

import copy
import re

MAX_REPERES = 64
MAX_HISTORIQUE = 100
_HEX = re.compile(r"^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def hex_valide(texte) -> str | None:
    """`#rrggbb` en minuscules pour `#abc`, `abc`, `#AABBCC`, `aabbcc` (espaces autour ignorés) ; None si ce n'est pas une couleur."""
    m = _HEX.match(texte.strip()) if isinstance(texte, str) else None
    if not m:
        return None
    h = m.group(1).lower()
    return "#" + ("".join(c * 2 for c in h) if len(h) == 3 else h)


def _rvb(c: str) -> tuple[int, int, int]:
    h = hex_valide(c) or "#000000"
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def trier(stops: list) -> list:
    return sorted(stops, key=lambda s: s["pos"])


def couleur_a(stops: list, pos: float) -> str:
    """Couleur du dégradé à la position `pos` (interpolation linéaire entre les deux repères voisins)."""
    st = trier(stops)
    if pos <= st[0]["pos"]:
        return hex_valide(st[0]["couleur"]) or "#000000"
    for a, b in zip(st, st[1:]):
        if a["pos"] <= pos <= b["pos"]:
            t = (pos - a["pos"]) / max(1e-6, b["pos"] - a["pos"])
            return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(_rvb(a["couleur"]), _rvb(b["couleur"])))
    return hex_valide(st[-1]["couleur"]) or "#000000"


def inverser(stops: list) -> None:
    for st in stops:
        st["pos"] = round(1 - st["pos"], 3)


def repartir(stops: list) -> None:
    """Répartit les repères à égale distance de 0 à 1, dans l'ordre où ils sont rangés (les couleurs ne changent pas)."""
    rang = trier(stops)
    n = len(rang)
    for k, st in enumerate(rang):
        st["pos"] = round(k / (n - 1), 3) if n > 1 else 0.0


def miroir(stops: list) -> None:
    """Le dégradé est replié : il occupe la première moitié, puis se répète à l'envers dans la seconde (le repère central n'existe qu'une fois)."""
    moitie = [{"pos": round(s["pos"] / 2, 3), "couleur": s["couleur"]} for s in trier(stops)]
    reflet = [{"pos": round(1 - s["pos"], 3), "couleur": s["couleur"]} for s in reversed(moitie) if s["pos"] < 0.5]
    stops[:] = moitie + reflet if len(moitie) + len(reflet) <= MAX_REPERES else moitie


def dupliquer(stops: list, i: int) -> int:
    """Ajoute une copie du repère `i`, juste après lui (au milieu vers le suivant, ou un peu plus loin s'il est le dernier) ; renvoie son indice. -1 si impossible."""
    if not 0 <= i < len(stops) or len(stops) >= MAX_REPERES:
        return -1
    pos = stops[i]["pos"]
    suivants = [s["pos"] for s in stops if s["pos"] > pos]
    nouvelle = (pos + min(suivants)) / 2 if suivants else (pos + 0.05 if pos < 0.95 else pos - 0.05)
    stops.append({"pos": round(nouvelle, 3), "couleur": stops[i]["couleur"]})
    return len(stops) - 1


class Historique:
    """Annuler / rétablir : des instantanés de la liste de repères (100 au plus). `noter(état)` après chaque modification."""

    def __init__(self, depart: list):
        self._etats = [copy.deepcopy(depart)]
        self._i = 0

    def noter(self, stops: list) -> None:
        if stops == self._etats[self._i]:
            return
        del self._etats[self._i + 1:]
        self._etats.append(copy.deepcopy(stops))
        if len(self._etats) > MAX_HISTORIQUE:
            del self._etats[0]
        self._i = len(self._etats) - 1

    def peut_annuler(self) -> bool:
        return self._i > 0

    def peut_retablir(self) -> bool:
        return self._i < len(self._etats) - 1

    def annuler(self) -> list | None:
        if not self.peut_annuler():
            return None
        self._i -= 1
        return copy.deepcopy(self._etats[self._i])

    def retablir(self) -> list | None:
        if not self.peut_retablir():
            return None
        self._i += 1
        return copy.deepcopy(self._etats[self._i])
