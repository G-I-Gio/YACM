"""Blocs de texte riche : N blocs (déclarés par le type, `blocs` de l'instance) qui coulent dans une même zone et contournent les objets « contour ».
Un bloc peut avoir sa propre zone (valeur `zone_<id>`) : il coule alors seul dans cette zone. Taille automatique commune : la taille de
chaque bloc est `ratio_<id>` × la taille commune, sauf taille manuelle (`taille_<id>`)."""
from yacm_engine.api import QRectF, clamp_px, dessiner_mots, item, layout_flow, parse_markup, tr




def rendu(c):
    zx, zy, zw, zh = c.v("zone")
    if not any(c.visible(k) for k in c.v("etend_si_absents") if isinstance(k, str)):
        zh += c.v("extension_h")
    commune = QRectF(zx, zy, zw, zh)
    blocs = c.node.spec.get("blocs_resolus") or []
    actifs = [b for b in blocs if c.visible(f"{c.id}.{b['id']}")]
    if actifs:
        c.rep.items.append(item(c.id, c.inst.get("nom") or c.node.nom, "struct", commune.center().x(), commune.center().y(), zw, zh, 0, True))
    mask, margin = c.mask()
    sv = c.seuils()
    il = c.v("interligne")
    infos = []
    for b in actifs:
        i = b["id"]
        paras = parse_markup(c.v(i), base_b=c.v(f"{i}_gras"), base_i=bool(c.v(f"{i}_italique")))
        if not any(paras):
            continue
        zone = c.v(f"zone_{i}")
        region = QRectF(*zone) if zone else commune
        infos.append({"id": i, "paras": paras, "fam": c.v(f"police_{i}"), "man": clamp_px(c.v(f"taille_{i}")),
                      "ratio": c.v(f"ratio_{i}") or 1.0, "region": region, "propre": bool(zone)})
    if not infos:
        return

    def tailles(px):
        return {b["id"]: (int(b["man"]) if b["man"] else max(8, round(px * b["ratio"]))) for b in infos}

    def construire(px_de, cote=False):
        """Place les blocs : ceux de la zone commune ensemble, chaque bloc à zone propre seul. Renvoie (tout tient, éléments à dessiner, image « au milieu » utilisée)."""
        fits, placed, milieu = True, [], False
        groupes = [[b for b in infos if not b["propre"]]] + [[b] for b in infos if b["propre"]]
        for g in groupes:
            if not g:
                continue
            blocks = [{"paras": b["paras"], "px": px_de[b["id"]], "gap": c.v("espace_blocs") if k else 0, "family": b["fam"]} for k, b in enumerate(g)]
            res = layout_flow(blocks, g[0]["fam"], g[0]["region"], mask, margin if mask else 0, il, c.v("largeur_min_ligne"), align=c.v("alignement"), cote=cote, seuils=sv, tabulation=c.v("tabulation"))
            fits = fits and res.fits
            milieu = milieu or res.milieu
            placed += [(it, g[0]["fam"]) for it in res.items]
        return fits, placed, milieu

    manuelles = all(b["man"] for b in infos)
    if manuelles:
        candidats = [tailles(0)]
    else:
        rng = range(int(clamp_px(c.v("taille_max"), 80)), int(clamp_px(c.v("taille_min"), 14)) - 1, -1)
        candidats = [tailles(px) for px in rng]
    fits, placed, px_de = False, [], candidats[-1] if candidats else {}
    milieu = False
    for px_de in candidats:
        fits, placed, milieu = construire(px_de)
        if fits:
            break
    if milieu:
        # Image « au milieu » : les lignes passent dessous. Si cela oblige à rétrécir beaucoup le texte (grande image), on essaie de faire couler le
        # texte à côté de l'image ; ce mode n'est retenu que s'il tient et permet une taille au moins 15 % plus grande (sinon : mode habituel).
        somme = lambda t: sum(t.values())
        for cand in candidats:
            if fits and somme(cand) < somme(px_de) * sv["gain_cote"]:
                break
            ok, plc, _ = construire(cand, cote=True)
            if ok:
                fits, placed, px_de = True, plc, cand
                break
    for i, px in px_de.items():
        c.rep.sizes[i] = px
    if not fits:
        c.rep.warnings.append(tr("Le texte déborde de sa zone (taille minimale atteinte)"))
    dessiner_mots(c.p, placed, c.v("peinture"), zy, zy + zh, c.v("contour"))
