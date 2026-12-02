"""Texte sur une ou plusieurs lignes, ajusté à sa zone (taille auto ou imposée), rempli d'une peinture (couleur ou dégradé)."""
from wqcards.api import draw_fit_text, tr


def render(c):
    zr = c.zone()
    if zr is None or not c.visible():
        return
    a = c.app
    draw_fit_text(c.p, c.rep, c.id, c.champ("texte"), zr, c.params, (a.get("polices") or {}).get(c.id, "Garamond"),
                  (a.get("tailles") or {}).get(c.id), (a.get("couleurs") or {}).get(c.id), tr(c.nom))
