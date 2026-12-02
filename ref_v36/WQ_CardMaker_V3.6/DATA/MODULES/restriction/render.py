from wqcards.api import QRectF, Qt, fit_block, item, paint_of, tr


def render(c):
    if not c.visible():
        return
    app, p = c.app, c.p
    rx, ry, rw, rh = c.zone() or [182, 962, 530, 91]
    box = c.image(app.get("restriction_image"))
    if box:
        p.save()
        p.setOpacity(app.get("restriction_opacite", 1.0))
        p.drawImage(QRectF(rx, ry, rw, rh), box)
        p.restore()
    txt = c.data.restriction_text(c.card).strip()
    rc = c.params
    if txt:
        mx, my = rc.get("marge", [10, 6])
        zone = QRectF(rx + mx, ry + my, rw - 2 * mx, rh - 2 * my)
        lines = [s.strip() for s in txt.split("\n") if s.strip()]
        size, items, cap, ok = fit_block(lines, (app.get("polices") or {}).get(c.id, "Garamond"), rc.get("gras", True), False, zone,
                                         rc.get("taille_max", 46), rc.get("taille_min", 18), 1.0, pad=(6, 4))
        c.rep.sizes[c.id] = size
        p.setPen(Qt.NoPen)
        for lp, base in items:
            p.setBrush(paint_of((app.get("couleurs") or {}).get(c.id), base - cap, base))
            p.drawPath(lp)
    c.rep.items.append(item(c.id, tr("Restriction de classe"), "struct", rx + rw / 2, ry + rh / 2, rw, rh, 0, True))
