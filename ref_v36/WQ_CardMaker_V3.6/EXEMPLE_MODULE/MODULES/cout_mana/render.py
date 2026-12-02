from wqcards.api import QColor, QRectF, Qt, draw_run


def render(c):
    if not c.visible():
        return
    p = c.p
    p.setBrush(QColor("#1d3f9a"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(640, 1000, 100, 100))
    txt = str(c.champ("cout", 0))
    draw_run(p, "Garamond", 60, True, False, 690 - 18 * len(txt), 1065, txt, QColor("#ffffff"))
