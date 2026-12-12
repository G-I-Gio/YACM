"""Conteneur de blocs : empile dans une zone les blocs de la carte (`blocs` : instances `{id, modele, actif, valeurs}`), chacun suivant un modèle déclaré par le type (`modeles`).
Champs d'un modèle : texte, texte_riche, symboles (d'une collection ; `@carte.<nom>` = valeur lue sur la carte via `contexte`), separateur.
La taille de texte est la plus grande (entre `taille_max` et `taille_min`) pour laquelle tout tient ; `mode` : les blocs se suivent (compact), se centrent ou se répartissent dans la hauteur.
Chaque bloc a sa poignée de sélection (`<instance>#<id du bloc>`) ; un débordement ou un symbole introuvable sort en avertissement."""
from yacm_engine.api import QBrush, QColor, QFontMetricsF, QPen, QRectF, Qt, draw_placed, item, tr
from yacm_engine.noeuds.conteneur_blocs.mesure import Contexte, mesurer


def pinceau_champ(ctx, champ):
    """Couleur propre du champ, sinon peinture de l'élément (couleur ou dégradé) ; None : la couleur par défaut."""
    return QColor(champ["couleur"]) if champ.get("couleur") else ctx.pinceau


def dessiner_symboles(ctx, m, x, y):
    c = ctx.c
    options = m["champ"].get("collection", "")
    for cle, dx in zip(m["cles"], m["xs"]):
        chemin = ctx.symbole(options, cle)
        img = c.image(chemin) if chemin else None
        if not img or not img.width() or not img.height():
            c.rep.warnings.append(tr("Symbole introuvable : {v}", v=cle))
            continue
        k = min(m["cote"] / img.width(), m["cote"] / img.height())
        iw, ih = img.width() * k, img.height() * k
        c.p.drawImage(QRectF(x + dx + (m["cote"] - iw) / 2, y + (m["hauteur"] - ih) / 2, iw, ih), img)


def dessiner_texte(ctx, m, x, largeur, y, hauteur):
    c, ch = ctx.c, m["champ"]
    c.p.setFont(m["police"])
    c.p.setPen(QPen(QBrush(pinceau_champ(ctx, ch) or QColor("#151515")), 1))
    court = QFontMetricsF(m["police"]).elidedText(m["texte"], Qt.ElideRight, int(max(1, largeur)))
    if court != m["texte"]:
        c.rep.warnings.append(tr("Texte trop long : {v}", v=m["texte"]))
    aligne = Qt.AlignRight if ch.get("aligne") == "droite" else Qt.AlignLeft
    c.p.drawText(QRectF(x, y, largeur, hauteur), Qt.AlignVCenter | aligne, court)


def dessiner_champ(ctx, m, x, largeur, y, hauteur):
    if m["champ"]["type"] == "symboles":
        dessiner_symboles(ctx, m, x, y)
    else:
        dessiner_texte(ctx, m, x, largeur, y, hauteur)


def dessiner_ligne(ctx, li, y):
    """Une ligne : un texte riche ou un séparateur occupe toute la ligne, sinon les champs se rangent de gauche à droite."""
    c, ms = ctx.c, li["champs"]
    if not ms:
        return
    seul = ms[0]["champ"]["type"] if len(ms) == 1 else None
    if seul == "separateur":
        c.p.setPen(QColor("#777777"))
        c.p.drawLine(int(ctx.x), int(y + li["hauteur"] / 2), int(ctx.x + ctx.w), int(y + li["hauteur"] / 2))
    elif seul == "texte_riche":
        dessiner_riche(ctx, ms[0], y)
    else:
        dessiner_champs(ctx, ms, y, li["hauteur"])


def dessiner_riches(ctx, riches, y):
    for m in riches:
        dessiner_riche(ctx, m, y)


def dessiner_riche(ctx, m, y):
    ch = m["champ"]
    couleur = pinceau_champ(ctx, ch)
    for it in (m["res"].items if m["res"] else []):
        draw_placed(ctx.c.p, it, ch.get("police") or ctx.famille, brush=couleur, dy=y)


def dessiner_champs(ctx, ms, y, hauteur):
    """Champs de gauche, champ souple qui prend la place restante, champs de droite ; un texte riche (à côté d'autres champs) occupe le reste de la ligne."""
    dessiner_riches(ctx, [m for m in ms if m["champ"]["type"] == "texte_riche"], y)
    ms = [m for m in ms if m["champ"]["type"] != "texte_riche"]
    droite = [m for m in ms if m["champ"].get("aligne") == "droite"]
    souple = next((m for m in ms if m["champ"].get("souple") and m not in droite), None)
    gauche = [m for m in ms if m not in droite and m is not souple]
    libre = max(1, ctx.w - sum(m["largeur"] for m in gauche + droite))
    x = ctx.x
    for m in gauche + ([souple] if souple else []):
        largeur = libre if m is souple else m["largeur"]
        dessiner_champ(ctx, m, x, largeur, y, hauteur)
        x += largeur
    x = ctx.x + ctx.w - sum(m["largeur"] for m in droite)
    for m in droite:
        dessiner_champ(ctx, m, x, m["largeur"], y, hauteur)
        x += m["largeur"]


def choisir_taille(ctx, blocs, modeles, ecart):
    """(blocs mesurés, hauteur totale, tout tient) à la plus grande taille de texte qui tient, sinon à la plus petite."""
    c = ctx.c
    bas, haut = sorted((int(c.v("taille_min")), int(c.v("taille_max"))))
    for px in range(haut, bas - 1, -1):
        mesures, total, ok = mesurer(ctx, blocs, modeles, px, ecart)
        if total <= ctx.h and ok:
            break
    return mesures, total, ok


def depart(mode: str, libre: float, n: int, ecart: float) -> tuple[float, float]:
    """(décalage du premier bloc, écart entre blocs) selon le mode de répartition."""
    if mode == "centre" or (mode == "reparti" and n < 2):
        return libre / 2, ecart
    return 0.0, ecart + (libre / (n - 1) if mode == "reparti" else 0)


def rendu(c):
    modeles = c.v("modeles") or {}
    blocs = [b for b in (c.v("blocs") or []) if isinstance(b, dict) and b.get("actif", True) and b.get("modele") in modeles]
    if not c.visible() or c.v("zone") is None:
        return
    ctx = Contexte(c)
    c.rep.items.append(item(c.id, tr(c.nom), "struct", ctx.x + ctx.w / 2, ctx.y + ctx.h / 2, ctx.w, ctx.h, 0, True))      # la zone se sélectionne et se règle même sans bloc
    if not blocs:
        return
    mesures, total, ok = choisir_taille(ctx, blocs, modeles, c.v("espacement"))
    if total > ctx.h or not ok:
        c.rep.warnings.append(tr("Les blocs débordent de leur zone (taille minimale atteinte)"))
    decalage, ecart = depart(c.v("mode"), max(0, ctx.h - total), len(mesures), c.v("espacement"))
    y = ctx.y + decalage
    c.p.save()
    c.p.setClipRect(QRectF(ctx.x, ctx.y, ctx.w, ctx.h))
    for m in mesures:
        yl = y
        for li in m["lignes"]:
            dessiner_ligne(ctx, li, yl)
            yl += li["hauteur"]
        c.rep.items.append(item(f"{c.id}#{m['bloc']['id']}", m["modele"].get("nom", ""), "struct", ctx.x + ctx.w / 2, y + m["hauteur"] / 2, ctx.w, m["hauteur"], 0, False))
        y += m["hauteur"] + ecart
    c.p.restore()
