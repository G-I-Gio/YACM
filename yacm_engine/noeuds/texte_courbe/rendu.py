"""Texte riche sur un arc de cercle (voir `yacm_engine/texte_courbe.py` pour la géométrie et les conventions).

Les lettres sont posées et tournées le long de la ligne de base de l'arc, jamais déformées. La largeur de chaque lettre vient de la largeur cumulée du texte
(le crénage entre deux lettres de même style est donc pris en compte). Taille automatique : la plus grande entre `taille_min` et `taille_max` qui tient dans
`rayon × ouverture` ; si même la taille minimale déborde, elle est appliquée et un avertissement est écrit (comme les autres textes)."""
import unicodedata

from PySide6.QtGui import QTransform

from yacm_engine import texte_courbe as geo
from yacm_engine.api import QBrush, QFontMetricsF, QPainterPath, QPen, QRectF, Qt, item, make_font, paint_of, parse_markup, tr
from yacm_engine.i18n import tr_marque
from yacm_engine.draw import POLICE_REPLI, draw_path, face

PARTAGES = ("rayon", "ouverture", "espacement", "police", "peinture", "contour", "taille_max", "taille_min", "gras", "italique")


def groupes(s):
    """Lettres d'un texte ; un accent combinant ou un sélecteur de variation reste attaché à sa lettre."""
    sortie = []
    for ch in s:
        if sortie and (unicodedata.category(ch).startswith("M") or ch == "‍" or sortie[-1].endswith("‍")):
            sortie[-1] += ch
        else:
            sortie.append(ch)
    return sortie


def segments(texte, gras, italique):
    """[(chaîne, gras, italique, souligné, [lettres])] : paragraphes joints par une espace, suites de lettres de même style regroupées."""
    suites = []
    for i, para in enumerate(parse_markup(texte, gras, italique)):
        if i:
            suites.append((" ", gras, italique, False))
        for s, b, it, u in para:
            suites.append((s.replace("\t", " "), b, it, u))
    sortie = []
    for s, b, it, u in suites:
        if sortie and sortie[-1][1:4] == (b, it, u):
            sortie[-1] = (sortie[-1][0] + s, b, it, u)
        else:
            sortie.append((s, b, it, u))
    return [(s, b, it, u, groupes(s)) for s, b, it, u in sortie]


def mesurer(segs, police, px):
    """([(début, largeur, police, style, lettre)], …) pour une taille : positions d'après les largeurs cumulées (crénage compris)."""
    blocs, debut = [], 0.0
    for s, b, it, u, lettres in segs:
        f = make_font(police, px, b, it)
        fm = QFontMetricsF(f)
        avant, n = 0.0, 0
        for g in lettres:
            n += len(g)
            apres = fm.horizontalAdvance(s[:n])
            blocs.append((debut + avant, max(0.0, apres - avant), f, (b, it, u), g))
            avant = apres
        debut += avant
    return blocs


def reglage(c, nom):
    """Valeur d'une entrée ; une valeur de carte vide (`None`, réglage non personnalisé par le style) laisse la place à celle du type, puis à celle du nœud."""
    v = c.v(nom)
    if v is None:
        v = (c.inst.get("entrees") or {}).get(nom)
        if v is None or isinstance(v, dict):
            v = c.resoudre((c.node.entrees.get(nom) or {}).get("defaut"))              # (jeton « $defauts.police » compris)
    return v


def lire(c):
    """Réglages de l'arc, bornés : une valeur absente, absurde ou mal câblée donne un arc valable (jamais d'exception)."""
    n = geo.nombre
    maxi = int(n(reglage(c, "taille_max"), 100, 4, 400))
    contour = geo.dictionnaire(reglage(c, "contour"))
    police = reglage(c, "police")
    return {"rayon": n(reglage(c, "rayon"), 400, 1, 10000), "cx": n(reglage(c, "centre_x"), 400, -10000, 10000), "cy": n(reglage(c, "centre_y"), 600, -10000, 10000),
            "orientation": n(reglage(c, "orientation"), 0, -360, 360), "ouverture": n(reglage(c, "ouverture"), 90, 1, 180), "espace": n(reglage(c, "espacement"), 0, 0, 100),
            "maxi": maxi, "mini": min(maxi, int(n(reglage(c, "taille_min"), 12, 4, 400))), "cote": geo.cote_valide(reglage(c, "cote")), "contour": contour,
            "ep": n(contour.get("ep", 0), 0, 0, 200), "police": police if isinstance(police, str) and police else None,
            "peinture": geo.dictionnaire(reglage(c, "peinture")) or None}


def tracer(c, r, blocs, taille):
    """Chemins des lettres (normales, gras synthétique) posées sur l'arc."""
    poses = geo.positions([(d, w) for d, w, *_ in blocs], r["cx"], r["cy"], r["rayon"], r["orientation"], r["espace"], r["cote"])
    normal, synth = QPainterPath(), QPainterPath()
    for (_, w, f, (b, it, u), lettre), (x, y, a) in zip(blocs, poses):
        local = QPainterPath()
        local.addText(-w / 2, 0, f, lettre)
        if u and w:
            local.addRect(QRectF(-w / 2, taille * 0.09, w, max(1.0, taille / 14.0)))
        t = QTransform()
        t.translate(x, y)
        t.rotate(a)
        (synth if face(r["police"] or POLICE_REPLI, b, it)[2] else normal).addPath(t.map(local))
    return normal, synth


def peindre(c, r, normal, synth, taille):
    """Contour (derrière) puis remplissage ; renvoie le rectangle englobant."""
    tout = QPainterPath(normal)
    tout.addPath(synth)
    box = tout.boundingRect()
    c.p.save()
    try:
        if r["ep"]:
            pe = geo.dictionnaire(r["contour"].get("peinture")) or {"type": "couleur", "couleur": "#000000"}
            if pe.get("type") == "texte":
                pe = r["peinture"]
            c.p.setBrush(Qt.NoBrush)
            c.p.setPen(QPen(QBrush(paint_of(pe, box.top() - r["ep"], box.bottom() + r["ep"])), 2 * r["ep"], Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            c.p.drawPath(tout)
        brush = QBrush(paint_of(r["peinture"], box.top(), box.bottom()))
        draw_path(c.p, normal, taille, brush, False)
        if not synth.isEmpty():
            draw_path(c.p, synth, taille, brush, True)
    finally:
        c.p.restore()
    return box


def rendu(c):
    texte = str(c.v("texte") or "")
    sortie = {"texte": texte, **{k: reglage(c, k) for k in PARTAGES}}
    if not c.visible() or not texte.strip():
        return sortie
    r = lire(c)
    nom = tr_marque(c.nom)
    segs = segments(texte, bool(c.v("gras")), bool(c.v("italique")))
    if sum(len(s[4]) for s in segs) > geo.LIMITE_GROUPES:
        c.rep.warnings.append(tr("« {nom} » : texte trop long pour être courbé", nom=nom))
        return sortie
    place = geo.disponible(r["rayon"], r["ouverture"], r["ep"])
    taille, tient = geo.plus_grande_taille(lambda px: geo.longueur([(d, w) for d, w, *_ in mesurer(segs, r["police"], px)], r["espace"]), r["mini"], r["maxi"], place)
    if not tient:
        c.rep.warnings.append(tr("« {nom} » ne tient pas dans son arc (taille minimale atteinte)", nom=nom))
    normal, synth = tracer(c, r, mesurer(segs, r["police"], taille), taille)
    if normal.isEmpty() and synth.isEmpty():
        return sortie
    box = peindre(c, r, normal, synth, taille)
    c.rep.sizes[c.id] = taille
    cadre = item(c.id, nom, "struct", box.center().x(), box.center().y(), box.width() + 2 * r["ep"], box.height() + 2 * r["ep"], 0, False, False)
    cadre.update(ox=box.center().x() - r["cx"], oy=box.center().y() - r["cy"], pivot=(r["cx"], r["cy"]))          # écart du cadre au centre (pour déplacer l'arc) et point de rotation (poignée)
    c.rep.items.append(cadre)
    return sortie
