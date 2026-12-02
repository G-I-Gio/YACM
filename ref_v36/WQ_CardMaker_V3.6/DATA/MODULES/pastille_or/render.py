from wqcards.api import draw_coin, item, tr


def render(c):
    if not c.visible():
        return
    px0, py0 = c.zone()[:2] if c.zone() else (2, 917)
    cw, chh = draw_coin(c.p, c.data, c.params, c.app.get("pastille_image"), px0, py0, c.champ("valeur"))
    c.rep.items.append(item(c.id, tr("Pastille d'or"), "struct", px0 + cw / 2, py0 + chh / 2, cw, chh, 0, False))
