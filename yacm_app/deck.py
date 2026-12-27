"""Export du deck : planche unique (grille de cartes) pour Tabletop Simulator & co."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from yacm_engine import render_card, section_export
from yacm_engine.nombres import positif as _nombre
from yacm_engine.i18n import tr

# Profils d'export de planche : limites d'une plateforme ou d'une impression. Deux profils sont fournis ; un pack en ajoute (ou remplace)
# dans pack.json : "export": {"profil_defaut": "<id>", "profils": [{"id", "nom", "max_px"?, "max_lignes"?, "max_colonnes"?, "grille"?: [lignes, colonnes],
# "fond"?: "#rrggbb", "aide"?: "texte avec {c} colonnes, {r} lignes, {u} cartes"}]}
PROFIL_TTS = {"id": "tts", "nom": "Tabletop Simulator", "max_px": 8064, "max_lignes": 7, "max_colonnes": 10, "grille": [7, 10],
              "fond": "#000000", "aide": "Dans TTS : largeur {c}, hauteur {r}, nombre de cartes {u}."}
PROFIL_LIBRE = {"id": "libre", "nom": "Libre (sans limite)"}


def profils_export(pack=None) -> list[dict]:
    """Profils disponibles : libre, Tabletop Simulator, puis ceux du pack (un identifiant déjà connu est remplacé). Les profils invalides sont ignorés."""
    out = {p["id"]: dict(p) for p in (PROFIL_LIBRE, PROFIL_TTS)}
    brut = section_export.section(pack, "profils") or []
    for p in brut if isinstance(brut, list) else []:
        if not isinstance(p, dict) or not isinstance(p.get("id"), str) or not p["id"]:
            continue
        q = {"id": p["id"], "nom": str(p.get("nom") or p["id"])}
        for k in ("max_px", "max_lignes", "max_colonnes"):
            if _nombre(p.get(k)):
                q[k] = int(p[k])
        g = p.get("grille")
        if isinstance(g, (list, tuple)) and len(g) == 2 and all(_nombre(v) for v in g):
            q["grille"] = [int(g[0]), int(g[1])]
        if isinstance(p.get("fond"), str) and p["fond"].startswith("#"):
            q["fond"] = p["fond"]
        if isinstance(p.get("aide"), str):
            q["aide"] = p["aide"]
        out[q["id"]] = q
    return list(out.values())


def profil_defaut(pack, grille: dict | None = None) -> str:
    """Profil d'un deck : celui qu'il a enregistré ; sinon celui du pack ; sinon l'ancien réglage « limite TTS » (vrai par défaut)."""
    grille = grille or {}
    ids = {p["id"] for p in profils_export(pack)}
    for pid in (grille.get("profil"), section_export.section(pack, "profil_defaut")):
        if isinstance(pid, str) and pid in ids:
            return pid
    return "tts" if grille.get("limite_tts", True) else "libre"


def _profil(limite) -> dict:
    """Accepte un profil (dict), l'ancien booléen « limiter pour TTS » ou None."""
    if isinstance(limite, dict):
        return limite
    return PROFIL_TTS if limite is True else PROFIL_LIBRE


def sheet_plan(n_cards: int, rows: int, cols: int, limite, card_size) -> dict:
    """Taille de la planche et échelle de rendu (calculées sans rien dessiner). `card_size` = format du pack ; `limite` = profil d'export."""
    CARD_W, CARD_H = card_size
    pf = _profil(limite)
    scale = 1.0
    if pf.get("max_px"):
        scale = min(1.0, pf["max_px"] / (cols * CARD_W), pf["max_px"] / (rows * CARD_H))
    cw, ch = int(CARD_W * scale), int(CARD_H * scale)
    slots = rows * cols
    return {"scale": scale, "cell": (cw, ch), "size": (cw * cols, ch * rows), "slots": slots,
            "used": min(n_cards, slots), "overflow": max(0, n_cards - slots),
            "hors_limites": bool((pf.get("max_lignes") and rows > pf["max_lignes"]) or (pf.get("max_colonnes") and cols > pf["max_colonnes"])), "reduit": scale < 1.0}


def split_pages(files: list, slots: int) -> list[list]:
    """Cartes réparties en planches de `slots` emplacements (la dernière peut être incomplète). Un deck vide donne une liste vide."""
    slots = max(1, slots)
    return [files[i:i + slots] for i in range(0, len(files), slots)]


def page_name(name: str, i: int, n: int) -> str:
    """Nom du fichier de la planche i (à partir de 0) sur n : « DECK.png » seule, sinon « DECK_01.png », « DECK_02.png »…"""
    return name if n <= 1 else name.replace(".png", f"_{i + 1:0{max(2, len(str(n)))}d}.png")


MODES = ("marges", "rogne", "tel_quel")     # comment uniformiser des cartes de formats différents sur une planche


def card_format(data, f: Path) -> tuple[int, int]:
    """Format de sortie d'une carte du deck (celui de son type, sinon celui du pack)."""
    return tuple(data.pack.format_of(data.load_card(f).get("type")))


def group_by_format(data, files: list[Path]) -> dict[tuple, list[Path]]:
    """{format: [fichiers]} dans l'ordre du deck (le premier format rencontré vient en premier)."""
    out: dict[tuple, list[Path]] = {}
    for f in files:
        out.setdefault(card_format(data, f), []).append(f)
    return out


def reference_format(groups: dict[tuple, list]) -> tuple[int, int]:
    """Format de référence = le plus répandu (à égalité, le premier rencontré)."""
    return max(groups, key=lambda k: len(groups[k]))


def cell_size(groups: dict[tuple, list], mode: str) -> tuple[int, int]:
    if mode == "tel_quel":
        return max(w for w, _ in groups), max(h for _, h in groups)
    return reference_format(groups)


def _poser_carte(p, data, f, i: int, grille: tuple, mode: str, echelle: float) -> None:
    """Dessine la carte `f` dans la cellule `i` de la planche (`grille` = colonnes, largeur et hauteur de cellule)."""
    cols, cw, ch = grille
    card = data.load_card(f)
    w, h = data.pack.format_of(card.get("type"))
    sc = echelle if mode == "tel_quel" else (max(cw / w, ch / h) if mode == "rogne" else min(cw / w, ch / h))
    img = render_card(card, data.pack, scale=sc)
    x0, y0 = (i % cols) * cw, (i // cols) * ch
    p.save()
    p.setClipRect(QRectF(x0, y0, cw, ch))
    p.drawImage(QRectF(x0 + (cw - img.width()) / 2, y0 + (ch - img.height()) / 2, img.width(), img.height()), img)
    p.restore()


def export_sheet(data, files: list[Path], rows: int, cols: int, bg: str, profil, out: str | Path,
                 progress=None, mode: str = "marges") -> dict:
    """Dessine chaque carte directement à sa place (aucun rééchantillonnage de la planche).
    Formats mélangés : « marges » = chaque carte tient dans la cellule (proportions gardées, marges de la couleur de fond) ;
    « rogne » = elle remplit la cellule (débord coupé) ; « tel_quel » = taille native, cellule = plus grand format.
    progress(i, n) peut lever une exception pour annuler."""
    if rows <= 0 or cols <= 0:
        raise ValueError(tr("Lignes et colonnes doivent être supérieures à 0."))
    if not files:
        raise ValueError(tr("Le deck est vide."))
    groups = group_by_format(data, files)
    cell = cell_size(groups, mode)
    plan = sheet_plan(len(files), rows, cols, profil, cell)
    plan["formats"] = sorted(groups)
    cw, ch = plan["cell"]
    sheet = QImage(*plan["size"], QImage.Format_RGB32)
    if sheet.isNull():
        raise ValueError(tr("Planche trop grande pour la mémoire disponible."))
    sheet.fill(QColor(bg))
    p = QPainter(sheet)
    try:                                                  # le peintre est terminé même si une carte échoue ou si l'export est annulé (sinon Qt plante)
        used = files[:plan["slots"]]
        for i, f in enumerate(used):
            if progress:
                progress(i, len(used))
            _poser_carte(p, data, f, i, (cols, cw, ch), mode, plan["scale"])
    finally:
        p.end()
    out = Path(out)
    if out.suffix.lower() != ".png":
        out = out.with_suffix(".png")
    if not sheet.save(str(out), "PNG"):
        raise ValueError(tr("Impossible d'écrire : {f}", f=out))
    plan["fichier"] = str(out)
    return plan
