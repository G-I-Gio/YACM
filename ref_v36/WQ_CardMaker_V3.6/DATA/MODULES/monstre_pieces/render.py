"""Une pièce d'or « VAUT … OR » par monstre qui en a une. Signale sa présence aux règles (zone raccourcie)."""
from wqcards.api import draw_coin
from wqcards.monster import monstres_de


def render(c):
    mons = monstres_de(c.card, c.data, c.t.get("max_monstres", 2))
    pcs = c.params.get("pieces", {})
    coin_x, coin_y = pcs.get("x", [18, 174]), pcs.get("y", 990)
    any_coin = False
    if c.visible():
        for j, m in enumerate(mons):
            if str(m.get("or", "")).strip():
                draw_coin(c.p, c.data, c.params.get("pastille") or {}, c.app.get("pastille_image"),
                          coin_x[min(j, len(coin_x) - 1)], coin_y, m["or"])
                any_coin = True
    c.shared["pieces"] = any_coin
