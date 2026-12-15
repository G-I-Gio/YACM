"""Texte sur un arc de cercle : géométrie pure (aucune dépendance à Qt), utilisée par le nœud `texte_courbe`.

Conventions (px logiques de la carte, degrés) : 0° = sommet du cercle, les angles positifs tournent dans le sens horaire (comme une montre à l'écran).
- « extérieur » : les lettres pointent vers l'extérieur du cercle et le texte se lit dans le sens horaire (titre au-dessus d'un emblème) ;
- « centre » : les lettres pointent vers le centre et le texte se lit dans le sens antihoraire (inscription sous un emblème, lisible à l'endroit à 180°).
La ligne de base du texte suit le cercle de rayon `rayon` ; `orientation` est la direction, vue du centre, du milieu de l'inscription."""
from __future__ import annotations

import math

COTES = ("exterieur", "centre")
LIMITE_GROUPES = 1000                      # au-delà, le texte n'est pas composé (avertissement) : la mesure de chaque taille coûte autant de largeurs


def nombre(v, defaut: float, mini: float, maxi: float) -> float:
    """`v` borné à [mini, maxi] ; `defaut` si ce n'est pas un nombre fini (texte, `None`, NaN, infini, booléen)."""
    if isinstance(v, bool):
        return defaut
    try:
        v = float(v)
    except (TypeError, ValueError):
        return defaut
    return max(mini, min(maxi, v)) if math.isfinite(v) else defaut


def dictionnaire(v) -> dict:
    """`v` si c'est un dictionnaire (peinture, contour…), sinon `{}` : une valeur d'un autre type (liaison mal câblée, fichier abîmé) n'arrête pas le rendu."""
    return v if isinstance(v, dict) else {}


def cote_valide(v) -> str:
    return v if v in COTES else COTES[0]


def disponible(rayon: float, ouverture: float, marge: float = 0.0) -> float:
    """Longueur d'arc (px) offerte au texte : `rayon × ouverture`, moins une marge de chaque côté (débord du contour). Jamais négative."""
    return max(0.0, rayon * math.radians(ouverture) - 2 * max(0.0, marge))


def longueur(blocs, espacement: float) -> float:
    """Longueur totale du texte : fin du dernier bloc + espacement entre les blocs. `blocs` : [(début, largeur)], début mesuré depuis le début du texte."""
    if not blocs:
        return 0.0
    return blocs[-1][0] + blocs[-1][1] + espacement * (len(blocs) - 1)


def plus_grande_taille(mesure, mini: int, maxi: int, place: float) -> tuple[int, bool]:
    """Plus grande taille entière de `mini` à `maxi` dont `mesure(taille)` (longueur du texte) tient dans `place`. Renvoie (taille, tient) ;
    si même `mini` ne tient pas : (mini, False). `mesure` doit être croissante avec la taille (recherche par dichotomie)."""
    mini = max(1, int(mini))
    maxi = max(mini, int(maxi))
    if mesure(mini) > place:
        return mini, False
    bas, haut = mini, maxi
    while bas < haut:
        milieu = (bas + haut + 1) // 2
        if mesure(milieu) <= place:
            bas = milieu
        else:
            haut = milieu - 1
    return bas, True


def positions(blocs, cx: float, cy: float, rayon: float, orientation: float, espacement: float = 0.0, cote: str = "exterieur"):
    """[(x, y, angle)] : centre de chaque bloc sur le cercle et rotation (degrés, horaire) à donner au bloc pour qu'il suive la tangente.
    Le texte est centré sur `orientation`. `blocs` : [(début, largeur)] comme pour `longueur`."""
    if not blocs:
        return []
    total = longueur(blocs, espacement)
    sens = 1.0 if cote_valide(cote) == "exterieur" else -1.0
    sortie = []
    for k, (debut, largeur) in enumerate(blocs):
        s = debut + espacement * k + largeur / 2 - total / 2              # abscisse curviligne du milieu du bloc, depuis le milieu du texte
        a = math.radians(orientation) + sens * s / rayon
        angle = math.degrees(a) + (0.0 if sens > 0 else 180.0)
        sortie.append((cx + rayon * math.sin(a), cy - rayon * math.cos(a), angle))
    return sortie


def recentrer(cx: float, cy: float, rayon: float, orientation: float, nx: float, ny: float) -> tuple[float, float]:
    """Déplace le centre du cercle en (nx, ny) en gardant en place le milieu du texte : renvoie le (rayon, orientation) qui y ramènent.
    Le milieu du texte est au point du cercle situé dans la direction `orientation` (0° = en haut, sens horaire)."""
    ax, ay = milieu(cx, cy, rayon, orientation)
    return rayon_orientation(ax, ay, nx, ny, orientation)


def milieu(cx: float, cy: float, rayon: float, orientation: float) -> tuple[float, float]:
    """Point du cercle situé dans la direction `orientation` : le milieu du texte."""
    a = math.radians(orientation)
    return cx + rayon * math.sin(a), cy - rayon * math.cos(a)


def rayon_orientation(ax: float, ay: float, nx: float, ny: float, orientation_defaut: float = 0.0) -> tuple[float, float]:
    """(rayon, orientation) d'un cercle de centre (nx, ny) passant par le point (ax, ay) ; l'orientation précédente est gardée si le centre est sur le point."""
    vx, vy = ax - nx, ay - ny
    r = math.hypot(vx, vy)
    if r < 1.0:
        return 1.0, orientation_defaut
    o = math.degrees(math.atan2(vx, -vy))
    return r, o
