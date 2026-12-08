"""Annotations personnelles d'une palette : favoris, récents et étiquettes que l'utilisateur ajoute aux entrées, même verrouillées (pack, fichier).
Elles vivent dans `config.json` du dossier utilisateur, jamais dans un fichier partagé. Lecture tolérante : une valeur du mauvais type est ignorée, les
listes sont bornées (ce fichier peut avoir été édité à la main)."""
from __future__ import annotations

from typing import Any

from .entrees_palette import id_sur
from .recherche_palette import etiquettes_valides

MAX_FAVORIS = 500
MAX_RECENTS = 30
MAX_ENTREES_ETIQUETEES = 2000


def _identifiants(brut, limite: int) -> list[str]:
    if not isinstance(brut, list):
        return []
    out: list[str] = []
    for i in brut:
        if isinstance(i, str) and id_sur(i, "") and i not in out:
            out.append(i)
        if len(out) >= limite:
            break
    return out


def lire(brut, existants=None) -> dict:
    """{"favoris": [id], "recents": [id], "etiquettes": {id: [étiquettes]}} propre. `existants` (identifiants connus) : les autres sont laissés de côté à la lecture
    (un deck refermé fait disparaître ses entrées sans qu'on perde pour autant les annotations : on ne les efface pas de la configuration)."""
    brut = brut if isinstance(brut, dict) else {}
    etiq = brut.get("etiquettes") if isinstance(brut.get("etiquettes"), dict) else {}
    out: dict[str, Any] = {"favoris": _identifiants(brut.get("favoris"), MAX_FAVORIS), "recents": _identifiants(brut.get("recents"), MAX_RECENTS), "etiquettes": {}}
    for i, t in list(etiq.items())[:MAX_ENTREES_ETIQUETEES]:
        t = etiquettes_valides(t)
        if t and id_sur(i, ""):
            out["etiquettes"][i] = t
    if existants is not None:
        connus = set(existants)
        out = {"favoris": [i for i in out["favoris"] if i in connus], "recents": [i for i in out["recents"] if i in connus],
               "etiquettes": {i: t for i, t in out["etiquettes"].items() if i in connus}}
    return out


def basculer_favori(a: dict, ident: str) -> bool:
    """Ajoute l'entrée aux favoris (en tête) ou l'en retire ; renvoie True si elle y est maintenant. Modifie `a`."""
    if ident in a["favoris"]:
        a["favoris"].remove(ident)
        return False
    a["favoris"] = [ident, *a["favoris"]][:MAX_FAVORIS]
    return True


def noter_recent(a: dict, ident: str) -> None:
    """L'entrée vient d'être utilisée : elle passe en tête des récents. Modifie `a`."""
    a["recents"] = [ident, *(i for i in a["recents"] if i != ident)][:MAX_RECENTS]


def definir_etiquettes(a: dict, ident: str, etiquettes) -> None:
    """Remplace mes étiquettes sur l'entrée (liste vide : on les retire). Modifie `a`."""
    t = etiquettes_valides(etiquettes)
    if t:
        a["etiquettes"][ident] = t
    else:
        a["etiquettes"].pop(ident, None)


def oublier(a: dict, ident: str) -> None:
    """L'entrée n'existe plus (supprimée) : ses favoris, récents et étiquettes s'en vont. Modifie `a`."""
    a["favoris"] = [i for i in a["favoris"] if i != ident]
    a["recents"] = [i for i in a["recents"] if i != ident]
    a["etiquettes"].pop(ident, None)
