"""Constantes et petites fonctions partagées par l'espace de travail."""
from __future__ import annotations

import logging

import copy
import json
import os
from pathlib import Path


from yacm_engine import fichiers, styles as sty
from yacm_engine.i18n import N_


ROOT = Path(__file__).resolve().parent.parent.parent
CARD_EXT = fichiers.EXT_CARTE
DECK_EXT = fichiers.EXT_DECK
CARD_EXTS = fichiers.EXTS_CARTE

# placement par défaut d'un nouvel objet : fractions de la largeur / hauteur de la carte (et non des pixels fixes)
DEC_Y = 0.05208            # une image se place un peu au-dessus du centre (fraction de la hauteur)
MARGE_W = 0.02083          # marge de contour d'une image (fraction de la largeur)
TEXTE_L, TEXTE_H = 0.3906, 0.10417          # encart de texte : largeur, hauteur
TEXTE_MARGE_W = 0.015625
DECK_EXTS = fichiers.EXTS_DECK
IMG_EXTS = (".png", ".webp", ".jpg", ".jpeg", ".bmp")
CATEGORIES = [(c, N_(label)) for c, label in sty.CATEGORIES]


_log = logging.getLogger("yacm")

def read_json(path: Path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def slugify(s: str) -> str:
    return fichiers.nom_sur(s, "sans_nom")


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and "type" not in v:
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


