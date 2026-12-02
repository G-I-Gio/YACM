"""Bibliothèque des fiches de monstre (utilisée par les modules monstre_* et par l'éditeur) : liste des stats,
troncature des noms, ajustement de taille. Le dessin lui-même est fait par DATA/MODULES/monstre_*/render.py."""
from __future__ import annotations

from .i18n import N_
from .render import advance, draw_run

# (clé, libellé affiché dans l'éditeur — traduit ; le libellé dessiné sur la carte est celui du français, voir LIBELLES)
STATS = [("pv", N_("Points de vie")), ("mouvement", N_("Mouvement")), ("combat", N_("Combat")), ("tir", N_("Tir")),
         ("force", N_("Force")), ("endurance", N_("Endurance")), ("initiative", N_("Initiative")),
         ("attaques", N_("Attaques")), ("armure", N_("Armure")), ("dommages", N_("Dommages"))]
LIBELLES_CARTE = {k: lib for k, lib in STATS}      # texte français dessiné sur la carte (indépendant de la langue de l'interface)


def elide(text: str, family, px, bold, max_w: float) -> str:
    """Texte tronqué (avec …) pour tenir dans max_w."""
    if advance(family, px, bold, False, text) <= max_w:
        return text
    while text and advance(family, px, bold, False, text.rstrip() + "…") > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


def shrink_to(text: str, family, px, bold, max_w: float, min_px=18):
    while px > min_px and advance(family, px, bold, False, text) > max_w:
        px -= 1
    return px


def _draw(p, family, px, bold, x, base, text, brush, align="l"):
    """Texte à la ligne de base `base` ; x = bord gauche (l), centre (c) ou bord droit (r)."""
    if not text:
        return
    w = advance(family, px, bold, False, text)
    x0 = x - w / 2 if align == "c" else x - w if align == "r" else x
    draw_run(p, family, px, bold, False, x0, base, text, brush)


def monstres_de(card: dict, data, maxi: int = 2) -> list[dict]:
    """Monstres de la carte (1 ou 2 ; au moins un monstre vierge)."""
    return [m for m in (card.get("monstres") or [])][:int(maxi)] or [data.new_monster()]
