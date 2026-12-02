"""Aides communes aux nœuds monstres (texte posé sur une ligne de base, troncature, jets pour toucher)."""
import re

from yacm_engine.api import advance, draw_run


def draw(p, family, px, bold, x, base, text, brush, align="l"):
    """Texte à la ligne de base `base` ; x = bord gauche (l), centre (c) ou bord droit (r)."""
    if not text:
        return
    w = advance(family, px, bold, False, text)
    x0 = x - w / 2 if align == "c" else x - w if align == "r" else x
    draw_run(p, family, px, bold, False, x0, base, text, brush)


def elide(text, family, px, bold, max_w):
    if advance(family, px, bold, False, text) <= max_w:
        return text
    while text and advance(family, px, bold, False, text.rstrip() + "…") > max_w:
        text = text[:-1]
    return text.rstrip() + "…"


def shrink_to(text, family, px, bold, max_w, min_px=18):
    while px > min_px and advance(family, px, bold, False, text) > max_w:
        px -= 1
    return px


def jets(table: dict, combat) -> list:
    """Les 10 jets pour toucher d'un monstre selon son Combat (10 cases vides si le Combat n'est pas dans la table)."""
    m = re.match(r"\s*(\d+)", str(combat or ""))
    row = (table.get("niveaux") or {}).get(str(int(m.group(1)))) if m else None
    row = [str(x) for x in (row or [])][:10]
    return row + [""] * (10 - len(row))


def toucher_de(table: dict, monstre: dict) -> list:
    if monstre.get("toucher_auto", True):
        return jets(table, (monstre.get("stats") or {}).get("combat"))
    row = [str(x) for x in (monstre.get("toucher") or [])][:10]
    return row + [""] * (10 - len(row))
