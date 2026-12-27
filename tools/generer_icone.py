"""Génère les PNG et l'ICO de l'icône de YACM à partir des SVG sources (DATA/icone/yacm.svg, yacm_petit.svg).

Usage : python tools/generer_icone.py
Les petites tailles (16 et 24 px) viennent de la version simplifiée (yacm_petit.svg), les autres de yacm.svg.
Aucune dépendance autre que PySide6 (QtSvg) ; l'ICO est écrit à la main (PNG compressés, lus par Windows Vista et suivants)."""
from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from yacm_app.icone import DOSSIER, TAILLES, TAILLES_PETITES                  # noqa: E402


def _png(svg: Path, taille: int) -> bytes:
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    rendu = QSvgRenderer(str(svg))
    img = QImage(taille, taille, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    rendu.render(p)
    p.end()
    octets = QByteArray()
    tampon = QBuffer(octets)
    tampon.open(QIODevice.WriteOnly)
    img.save(tampon, "PNG")
    return bytes(octets)


def _ico(images: dict[int, bytes]) -> bytes:
    """ICO « PNG compressé » : 256 px s'écrit 0 dans l'en-tête."""
    n = len(images)
    corps, entetes, decalage = b"", b"", 6 + 16 * n
    for t, donnees in sorted(images.items()):
        octet = 0 if t >= 256 else t
        entetes += struct.pack("<BBBBHHII", octet, octet, 0, 0, 1, 32, len(donnees), decalage + len(corps))
        corps += donnees
    return struct.pack("<HHH", 0, 1, n) + entetes + corps


def main() -> int:
    from PySide6.QtGui import QGuiApplication
    globals()["_app"] = QGuiApplication([])                                    # QImage / QPainter l'exigent (référence gardée)
    (DOSSIER / "png").mkdir(parents=True, exist_ok=True)
    images = {}
    for t in TAILLES:
        svg = DOSSIER / ("yacm_petit.svg" if t in TAILLES_PETITES else "yacm.svg")
        images[t] = _png(svg, t)
        (DOSSIER / "png" / f"yacm_{t}.png").write_bytes(images[t])
    (DOSSIER / "yacm.ico").write_bytes(_ico(images))
    print(f"{len(images)} tailles écrites dans {DOSSIER}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
