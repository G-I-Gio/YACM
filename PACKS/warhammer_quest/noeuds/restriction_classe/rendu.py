"""Restriction de classe (« B-E-N-S Uniquement ») : encadré + texte ajusté. Les classes viennent de la table `classes` du pack."""
from yacm_engine.api import QRectF, Qt, fit_block, item, paint_of, tr


def _classe(c: dict, champ: str, table: dict) -> str:
    """Nom ou initiale d'une classe dans la langue de la carte (clé « classe.<champ>.<id> » de la section `cartes`)."""
    return table.get(f"classe.{champ}.{c['id']}", c[champ])


def texte_restriction(r: dict, classes: list[dict], table: dict | None = None) -> str:
    if r.get("mode") == "libre":
        return r.get("libre", "")
    order = {c["id"]: c for c in classes}
    table = table or {}
    sel = [order[i] for i in sorted(r.get("classes", []), key=lambda i: order.get(i, {}).get("ordre", 99)) if i in order]
    if not sel:
        return ""
    suffix = r.get("suffixe", " Uniquement")
    if r.get("affichage", "initiales") == "noms":
        return ", ".join(_classe(c, "nom", table) for c in sel) + suffix
    return "-".join(_classe(c, "initiale", table) for c in sel) + suffix


def rendu(c):
    if not c.visible():
        return
    p = c.p
    rx, ry, rw, rh = c.v("zone")
    with c.tourne(rx + rw / 2, ry + rh / 2):
        box = c.image(c.v("image"))
        if box:
            p.save()
            p.setOpacity(c.v("opacite"))
            p.drawImage(QRectF(rx, ry, rw, rh), box)
            p.restore()
        txt = texte_restriction(c.v("restriction") or {}, c.table("classes").get("classes", []), c.root.traduction).strip()
        if txt:
            mx, my = c.v("marge")
            zone = QRectF(rx + mx, ry + my, rw - 2 * mx, rh - 2 * my)
            lines = [s.strip() for s in txt.split("\n") if s.strip()]
            size, items, cap, ok = fit_block(lines, c.v("police"), c.v("gras"), False, zone, c.v("taille_max"), c.v("taille_min"),
                                             1.0, pad=(6, 4))
            c.rep.sizes[c.id] = size
            p.setPen(Qt.NoPen)
            for lp, base in items:
                p.setBrush(paint_of(c.v("peinture"), base - cap, base))
                p.drawPath(lp)
    c.rep.items.append(item(c.id, tr("Restriction de classe"), "struct", rx + rw / 2, ry + rh / 2, rw, rh, c.rotation(), True, True))
