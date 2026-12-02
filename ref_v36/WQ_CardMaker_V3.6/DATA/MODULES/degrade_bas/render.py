"""Panneau dégradé sous le cadre (le cadre découpe ses coins arrondis)."""
from wqcards.api import QRectF, paint_of


def render(c):
    if not c.visible():
        return
    x, y, w, h = c.params.get("rect", [5, 511, 758, 634])
    c.p.save()
    c.p.setOpacity(float(c.params.get("opacite", 1.0)))
    c.p.fillRect(QRectF(x, y, w, h), paint_of((c.app.get("degrade_bas") or {}).get("peinture"), y, y + h))
    c.p.restore()
