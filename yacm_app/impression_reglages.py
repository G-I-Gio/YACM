"""Réglages d'impression mémorisés dans config.json : remise en forme avant que la fenêtre ne les lise.

Le fichier peut avoir été modifié à la main ou venir d'une autre version : une valeur de mauvais type (texte à la place d'un nombre, liste trop
courte, `Infinity`…) est simplement retirée, et la fenêtre prend alors sa valeur par défaut."""
from __future__ import annotations

import math

NOMBRES = ("fond_perdu_mm", "visuel_rayon_mm", "rayon_coin_mm", "marge_mm", "ecart_pli_mm", "dpi")
LISTES = {"taille_mm": 2, "page_mm": 2, "calage_mm": 2, "bord_cotes_mm": 4, "bord_hv_mm": 2}      # clé : nombre de valeurs attendu
TEXTES = ("dossier_png", "couleur", "format", "source_dos", "coins", "mode_fond", "page", "orientation", "retournement", "pli", "reperes_mode",
          "reperes_faces", "bord_mode")
LOGIQUES = ("visuel_arrondi", "reperes", "calage", "reperes_prolonger")


def _nombre(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _valide(cle: str, v) -> bool:
    if cle in NOMBRES:
        return _nombre(v)
    if cle in LISTES:
        return isinstance(v, (list, tuple)) and len(v) == LISTES[cle] and all(_nombre(x) for x in v)
    if cle == "bord_blanc_mm":
        return _nombre(v) or (isinstance(v, (list, tuple)) and len(v) == 4 and all(_nombre(x) for x in v))
    if cle == "dos_projet":
        return v is None or isinstance(v, str)
    return isinstance(v, str) if cle in TEXTES else isinstance(v, bool) if cle in LOGIQUES else True


def nettoyer(cfg) -> dict:
    """Copie de `cfg` sans les valeurs de mauvais type ; autre chose qu'un dictionnaire = aucun réglage."""
    return {k: v for k, v in cfg.items() if _valide(k, v)} if isinstance(cfg, dict) else {}
