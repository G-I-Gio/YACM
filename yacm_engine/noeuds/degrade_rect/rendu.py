"""Rectangle rempli d'une peinture (couleur ou dégradé vertical), avec opacité — ex. panneau sous un cadre.
Quand l'élément expose sa position en calque (`rect`), il est déplaçable, redimensionnable et tournant ; sinon il est fixe."""
from yacm_engine.api import QRectF, item, paint_of, tr


def rendu(c):
    if not c.visible():
        return
    x, y, w, h = c.v("rect")
    c.p.save()
    c.p.setOpacity(float(c.v("opacite")))
    with c.tourne(x + w / 2, y + h / 2):
        c.p.fillRect(QRectF(x, y, w, h), paint_of(c.v("peinture"), y, y + h))
    c.p.restore()
    if (c.inst.get("expose") or {}).get("rect") == "calque":
        c.rep.items.append(item(c.id, tr(c.nom), "struct", x + w / 2, y + h / 2, w, h, c.rotation(), True, True))
