"""Changement de format (en pixels) d'un pack : mise à l'échelle des cartes faites pour l'ancien format (aucune dépendance à Qt).

Un pack qui change de format le déclare dans son `pack.json` :
    "historique_format": [{"version": "2.0", "avant": [largeur, hauteur]}]
= « les fichiers enregistrés avec une version du pack antérieure à 2.0 ont été faits pour ce format (en pixels) ».
À l'ouverture, `adapter` étire alors les zones, les objets et les encarts de ces cartes au nouveau format (le fond, lui, est étiré au rendu) ;
le fichier n'est réécrit qu'à l'enregistrement suivant, qui porte la nouvelle version du pack : la conversion ne se répète jamais."""
from __future__ import annotations

import re


def _version(texte) -> tuple[int, ...] | None:
    if not isinstance(texte, str):
        return None
    morceaux = re.findall(r"\d+", texte)
    return tuple(int(m) for m in morceaux[:4]) if morceaux else None


def ancien_format(manifeste: dict, version_fichier) -> tuple[int, int] | None:
    """Format (largeur, hauteur) pour lequel un fichier enregistré avec `version_fichier` du pack a été fait, s'il diffère du format actuel."""
    v = _version(version_fichier)
    if v is None:
        return None
    actuel = manifeste.get("format")
    for etape in sorted(manifeste.get("historique_format") or [], key=lambda e: _version(e.get("version")) or ()):
        limite, avant = _version(etape.get("version")), etape.get("avant")
        if limite is None or not (isinstance(avant, list) and len(avant) == 2 and all(isinstance(n, (int, float)) and n > 0 for n in avant)):
            continue
        if v < limite:
            return (int(avant[0]), int(avant[1])) if list(avant) != list(actuel or []) else None
    return None


def _nombres(v, n: int) -> bool:
    return isinstance(v, list) and len(v) == n and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


def etirer_zone(z, sx: float, sy: float):
    """Zone [x, y, l, h] ou point [x, y] étirés ; toute autre valeur est rendue telle quelle."""
    if _nombres(z, 4):
        return [round(z[0] * sx), round(z[1] * sy), round(z[2] * sx), round(z[3] * sy)]
    if _nombres(z, 2):
        return [round(z[0] * sx), round(z[1] * sy)]
    return z


NOEUDS_TEXTE = ("texte_ajuste",)        # textes courts : zone étirée avec la carte par son centre, hauteur suivant la largeur (mêmes tailles, mêmes retours à la ligne)


def etirer_zone_texte(z, sx: float, sy: float):
    """Zone d'un texte court : le centre suit l'étirement de la carte, la hauteur suit la largeur (le rapport de la zone ne change pas)."""
    if not _nombres(z, 4):
        return etirer_zone(z, sx, sy)
    x, y, w, h = z
    centre, hauteur = (y + h / 2) * sy, h * sx
    return [round(x * sx), round(centre - hauteur / 2), round(w * sx), round(hauteur)]


def instances_texte(pack, type_id) -> frozenset:
    """Éléments du type qui sont des textes courts (zone à étirer par `etirer_zone_texte`)."""
    graphe = (getattr(pack, "types", {}).get(type_id) or {}).get("graphe") or {}
    return frozenset(i for i, g in graphe.items() if isinstance(g, dict) and g.get("noeud") in NOEUDS_TEXTE)


def etirer_objet(o: dict, sx: float, sy: float) -> None:
    """Objet libre d'une carte : position du centre étirée ; encart de texte : taille étirée ; image : échelle suivant la largeur."""
    for cle, k in (("x", sx), ("y", sy)):
        if isinstance(o.get(cle), (int, float)) and not isinstance(o.get(cle), bool):
            o[cle] = round(o[cle] * k, 1)
    if o.get("kind") == "texte":
        for cle, k in (("l", sx), ("h", sy)):
            if isinstance(o.get(cle), (int, float)) and not isinstance(o.get(cle), bool):
                o[cle] = round(o[cle] * k)
    elif isinstance(o.get("echelle"), (int, float)) and not isinstance(o.get("echelle"), bool):
        o["echelle"] = round(o["echelle"] * sx, 4)


def etirer_carte(carte: dict, sx: float, sy: float, textes=frozenset()) -> dict:
    """Carte (ou style) étirée en place : valeurs dont la clé finit par « .zone » (`textes` : éléments à zone de texte court), objets libres."""
    valeurs = carte.get("valeurs")
    if isinstance(valeurs, dict):
        for cle, v in valeurs.items():
            if cle.endswith(".zone"):
                valeurs[cle] = (etirer_zone_texte if cle[:-5] in textes else etirer_zone)(v, sx, sy)
    for o in carte.get("objets") or []:
        if isinstance(o, dict):
            etirer_objet(o, sx, sy)
    return carte


def adapter(data: dict, pack) -> dict:
    """Étire les cartes d'un fichier lu (`fichiers.read`) si elles ont été faites pour un ancien format du pack actif. Renvoie `data` (modifié en place)."""
    info = data.get("pack")
    if not pack or not isinstance(info, dict) or info.get("id") != pack.id:
        return data                                        # cartes d'un autre pack : rien à étirer (un pack embarqué ne déclare pas d'historique)
    ancien = ancien_format(pack.manifest, info.get("version"))
    if ancien is None:
        return data
    W, H = pack.format
    sx, sy = W / ancien[0], H / ancien[1]
    brutes = data.get("cartes")
    cartes = [data["carte"]] if isinstance(data.get("carte"), dict) else [c for c in (brutes.values() if isinstance(brutes, dict) else ()) if isinstance(c, dict)]
    for c in cartes:
        etirer_carte(c, sx, sy, instances_texte(pack, c.get("type")))
    return data
