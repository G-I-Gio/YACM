"""Dessine une rangée de symboles choisis dans une collection (ex. les énergies d'une attaque) : `choix` = liste de valeurs de la collection `options`, dans l'ordre.
Les symboles ont tous la même taille (la plus grande qui tient dans la `zone`, au plus sa hauteur), alignés à gauche, au centre ou à droite (`alignement`) ; `espacement` les sépare ;
`maximum` (0 = sans limite) borne leur nombre : les suivants ne sont pas dessinés et un avertissement le dit. Sortie `valeur` : la liste des valeurs retenues."""
from yacm_engine.api import QRectF, item, tr


def valeurs_retenues(c) -> list[str]:
    cles = c.v("choix")
    cles = [str(v) for v in cles] if isinstance(cles, list) else []
    maximum = int(c.v("maximum") or 0)
    if maximum and len(cles) > maximum:
        c.rep.warnings.append(tr("{n} : {k} symboles, {m} au plus", n=c.nom, k=len(cles), m=maximum))
        cles = cles[:maximum]
    return cles


def positions(zone, n: int, ecart: float, alignement: str) -> tuple[float, list[float]]:
    """(côté d'un symbole, abscisse de chacun) pour `n` symboles dans la zone [x, y, l, h]."""
    x, _, w, h = zone
    cote = max(1.0, min(h, (w - ecart * (n - 1)) / n))
    total = n * cote + (n - 1) * ecart
    debut = x + {"droite": w - total, "centre": (w - total) / 2}.get(alignement, 0)
    return cote, [debut + i * (cote + ecart) for i in range(n)]


def rendu(c):
    cles = valeurs_retenues(c)
    sortie = {"valeur": cles}
    zone = c.v("zone")
    if not c.visible() or zone is None:
        return sortie
    x, y, w, h = zone
    options = {str(o["valeur"]): o for o in (c.v("options") or []) if not o.get("libre")}
    if cles:
        cote, xs = positions(zone, len(cles), float(c.v("espacement") or 0), c.v("alignement"))
        with c.tourne(x + w / 2, y + h / 2):
            for cle, px in zip(cles, xs):
                img = c.image(options[cle].get("image")) if cle in options else None
                if img is None or not img.width() or not img.height():
                    c.rep.warnings.append(tr("Symbole introuvable : {v}", v=cle))
                    continue
                k = min(cote / img.width(), cote / img.height())
                iw, ih = img.width() * k, img.height() * k
                c.p.drawImage(QRectF(px + (cote - iw) / 2, y + (h - ih) / 2, iw, ih), img)
    c.rep.items.append(item(c.id, tr(c.nom), "struct", x + w / 2, y + h / 2, w, h, c.rotation(), True, True))
    return sortie
