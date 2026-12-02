"""Export du deck : planche unique (grille de cartes) pour Tabletop Simulator & co."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from .render import render_card
from .i18n import tr

TTS_MAX_PX = 8064
TTS_MAX_ROWS, TTS_MAX_COLS = 7, 10
CARD_W, CARD_H = 768, 1152


def sheet_plan(n_cards: int, rows: int, cols: int, limit_tts: bool) -> dict:
    """Taille de la planche et échelle de rendu (calculées sans rien dessiner)."""
    scale = 1.0
    if limit_tts:
        scale = min(1.0, TTS_MAX_PX / (cols * CARD_W), TTS_MAX_PX / (rows * CARD_H))
    cw, ch = int(CARD_W * scale), int(CARD_H * scale)
    slots = rows * cols
    return {"scale": scale, "cell": (cw, ch), "size": (cw * cols, ch * rows), "slots": slots,
            "used": min(n_cards, slots), "overflow": max(0, n_cards - slots),
            "hors_tts": rows > TTS_MAX_ROWS or cols > TTS_MAX_COLS, "reduit": scale < 1.0}


def export_sheet(data, files: list[Path], rows: int, cols: int, bg: str, limit_tts: bool, out: str | Path,
                 progress=None) -> dict:
    """Dessine chaque carte directement à sa place (aucun rééchantillonnage de la planche).
    progress(i, n) peut lever une exception pour annuler."""
    if rows <= 0 or cols <= 0:
        raise ValueError(tr("Lignes et colonnes doivent être supérieures à 0."))
    plan = sheet_plan(len(files), rows, cols, limit_tts)
    if not files:
        raise ValueError(tr("Le deck est vide."))
    cw, ch = plan["cell"]
    sheet = QImage(*plan["size"], QImage.Format_RGB32)
    if sheet.isNull():
        raise ValueError(tr("Planche trop grande pour la mémoire disponible."))
    sheet.fill(QColor(bg))
    p = QPainter(sheet)
    used = files[:plan["slots"]]
    for i, f in enumerate(used):
        if progress:
            progress(i, len(used))
        card = data.load_card(f)
        img = render_card(card, data, scale=plan["scale"])
        p.drawImage(QRectF((i % cols) * cw, (i // cols) * ch, cw, ch), img)
    p.end()
    out = Path(out)
    if out.suffix.lower() != ".png":
        out = out.with_suffix(".png")
    if not sheet.save(str(out), "PNG"):
        raise ValueError(tr("Impossible d'écrire : {f}", f=out))
    plan["fichier"] = str(out)
    return plan
