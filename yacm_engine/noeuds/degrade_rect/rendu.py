"""Rectangle rempli d'une peinture (couleur ou dégradé), angles arrondis, bordure, avec opacité — ex. panneau sous un cadre.
Quand l'élément expose sa position en calque (`rect`), il est déplaçable, redimensionnable et tournant ; sinon il est fixe."""
from yacm_engine.api import dessiner_rect, item, tr


def rendu(c):
    if not c.visible():
        return
    x, y, w, h = c.v("rect")
    c.p.save()
    c.p.setOpacity(float(c.v("opacite")))
    with c.tourne(x + w / 2, y + h / 2):
        dessiner_rect(c.p, (x, y, w, h), c.v("peinture"), c.v("sens"), c.v("rayon"), c.v("bordure"))
    c.p.restore()
    if (c.inst.get("expose") or {}).get("rect") == "calque":
        c.rep.items.append(item(c.id, tr(c.nom), "struct", x + w / 2, y + h / 2, w, h, c.rotation(), True, True))
