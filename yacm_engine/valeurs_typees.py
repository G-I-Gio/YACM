"""Garde de type des valeurs d'entrée d'un nœud : une valeur de carte ou de style qui n'a pas le type déclaré par l'entrée (JSON modifié à la main, import, ancienne version) est
remplacée par le défaut du nœud au lieu de faire planter le nœud (`None` passe : les nœuds savent que « rien » veut dire « pas de valeur »). `ANY` n'est pas contrôlé."""
import math


def _nombre(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _liste_de_nombres(v, n: int) -> bool:
    return isinstance(v, (list, tuple)) and len(v) >= n and all(_nombre(x) for x in v[:n])


_CONTROLES = {
    "NOMBRE": _nombre,
    "BOOL": lambda v: isinstance(v, (bool, int)) and v in (0, 1, True, False),
    "TEXTE": lambda v: isinstance(v, str),
    "POLICE": lambda v: isinstance(v, str),
    "IMAGE": lambda v: isinstance(v, str),
    "LISTE": lambda v: isinstance(v, (list, tuple)),
    "TABLE": lambda v: isinstance(v, dict),
    "ENREGISTREMENT": lambda v: isinstance(v, dict),
    "PEINTURE": lambda v: isinstance(v, dict),
    "FOND": lambda v: isinstance(v, dict),
    "RECT": lambda v: _liste_de_nombres(v, 4),
    "POINT": lambda v: _liste_de_nombres(v, 2),
}


def corrige(type_entree: str | None, valeur):
    """`(valeur, ok)` : ok est faux quand `valeur` n'a pas le type de l'entrée (le nombre, le texte… sont convertis quand c'est sans risque)."""
    if valeur is None or type_entree not in _CONTROLES:
        return valeur, True
    if type_entree == "NOMBRE" and isinstance(valeur, str):          # « 12 » saisi comme texte : converti ; « » ou « abc » : refusé
        try:
            nombre = float(valeur)
        except ValueError:
            return valeur, False
        return (int(nombre) if nombre.is_integer() and math.isfinite(nombre) else nombre), math.isfinite(nombre)
    if type_entree == "TEXTE" and isinstance(valeur, (int, float)) and not isinstance(valeur, bool) and math.isfinite(valeur):
        return str(valeur), True                         # un nombre saisi dans un champ de texte reste lisible
    return valeur, bool(_CONTROLES[type_entree](valeur))
