"""Refait les images plein cadre d'un pack au nouveau format (780 × 1230) SANS déformer les disques ni les textes.

Usage : python tools/recadrer_images_pack.py <ancien_pack> <pack_a_ecrire>
L'image d'origine (768 × 1152) est étirée ; les objets « ronds » ou « texte » (médaillons M / E, disque du passage de niveau, bandeaux de
pièces, pastilles de type de pouvoir) en sont d'abord effacés, puis recollés à l'échelle uniforme (celle de la largeur) :
les disques restent des disques, les lettres gardent leurs proportions."""
from __future__ import annotations

import sys
from pathlib import Path

try:
    import numpy as np
    from PIL import Image, ImageDraw
except ImportError as exc:                           # outil de développement : dépendances dans requirements-dev.txt
    raise SystemExit(f"Dépendance manquante ({exc.name}) : pip install -r requirements-dev.txt")

ANCIEN, NOUVEAU = (768, 1152), (780, 1230)
SX, SY = NOUVEAU[0] / ANCIEN[0], NOUVEAU[1] / ANCIEN[1]

CADRES_DISQUES = ["FONDS/monstre_cadre_mono.png", "FONDS/monstre_cadre_multi.png", "FONDS/evenement_cadre.png",
                  "FONDS/evenement_simple_cadre.png", "FONDS/passage_cadre.png"]
BANDEAUX = [f"FONDS/pieces_bandeau_{n}{s}.png" for n in ("couloir", "donjon", "objectif") for s in ("", ".en", ".es")]
TYPES_POUVOIR = [f"MEDAILLONS/pouvoir/type_{n}{s}.png" for n in ("attaque", "defense", "soins", "special") for s in ("", ".en", ".es")]
DISQUE = 100                       # côté de la boîte d'un médaillon (px, ancien format)


def _etirer(im: Image.Image) -> Image.Image:
    return im.resize(NOUVEAU, Image.LANCZOS)


def _coller_uniforme(base: Image.Image, crop: Image.Image, cx: float, cy: float, masque: Image.Image | None = None) -> None:
    """Colle `crop` (ancien format) à l'échelle SX, centré en (cx, cy) du nouveau format ; remplace les pixels (alpha compris)."""
    w, h = round(crop.width * SX), round(crop.height * SX)
    c = crop.resize((w, h), Image.LANCZOS)
    m = (masque.resize((w, h), Image.LANCZOS) if masque is not None else Image.new("L", (w, h), 255))
    x0, y0 = round(cx - w / 2), round(cy - h / 2)
    zone = np.array(base.crop((x0, y0, x0 + w, y0 + h))).astype(float)
    nouveau = np.array(c).astype(float)
    a = np.array(m).astype(float)[..., None] / 255
    base.paste(Image.fromarray((zone * (1 - a) + nouveau * a).round().astype("uint8"), "RGBA"), (x0, y0))


def _disque_masque(rayon: float, taille: int) -> Image.Image:
    m = Image.new("L", (taille * 8, taille * 8), 0)
    ImageDraw.Draw(m).ellipse((taille * 4 - rayon * 8, taille * 4 - rayon * 8, taille * 4 + rayon * 8, taille * 4 + rayon * 8), fill=255)
    return m.resize((taille, taille), Image.LANCZOS)


def cadre_a_disques(src: Image.Image, nom: str) -> Image.Image:
    """Deux médaillons (haut gauche, haut droit) ou un seul (passage de niveau : disque blanc à gauche)."""
    src = src.convert("RGBA")
    couleur = src.getpixel((DISQUE + 10, 20))                    # couleur de la barre du haut, à côté du médaillon
    positions = [0] if "passage" in nom else [0, ANCIEN[0] - DISQUE]
    masque = _disque_masque(DISQUE / 2 + .5, DISQUE)
    base = src.copy()
    for x in positions:
        zone = base.crop((x, 0, x + DISQUE, DISQUE))
        plein = Image.new("RGBA", zone.size, couleur)
        base.paste(Image.composite(plein, zone, _disque_masque(DISQUE / 2 + 1, DISQUE)), (x, 0))        # le disque est remplacé par la couleur de la barre
    out = _etirer(base)
    for x in positions:
        crop = src.crop((x, 0, x + DISQUE, DISQUE))
        cx = DISQUE / 2 * SX if x == 0 else NOUVEAU[0] - DISQUE / 2 * SX
        _coller_uniforme(out, crop, cx, DISQUE / 2 * SX, masque)
    return out


def _boite(alpha: np.ndarray, y0: int, y1: int, ok) -> tuple[int, int, int, int] | None:
    sel = ok.copy()
    sel[:y0] = False
    sel[y1:] = False
    ys, xs = np.nonzero(sel)
    return (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1) if len(xs) else None


def objet_transparent(src: Image.Image, boite, marge: int = 2) -> Image.Image:
    """Image étirée sans l'objet contenu dans `boite` (fond transparent), puis l'objet recollé à l'échelle uniforme, centre étiré avec la carte."""
    x0, y0, x1, y1 = boite
    x0, y0, x1, y1 = max(x0 - marge, 0), max(y0 - marge, 0), min(x1 + marge, src.width), min(y1 + marge, src.height)
    crop = src.crop((x0, y0, x1, y1))
    base = src.copy()
    base.paste(Image.new("RGBA", crop.size, (0, 0, 0, 0)), (x0, y0))
    out = _etirer(base)
    _coller_uniforme(out, crop, (x0 + x1) / 2 * SX, (y0 + y1) / 2 * SY)
    return out


def bandeau(src: Image.Image) -> Image.Image:
    """Bandeau de pièce : le texte (pixels sombres) est recollé à l'échelle uniforme ; les filets colorés sont étirés."""
    src = src.convert("RGBA")
    a = np.array(src)
    sombre = (a[..., 3] > 128) & (a[..., :3].max(-1) < 110)
    boite = _boite(a[..., 3], 900, src.height, sombre)
    return objet_transparent(src, boite) if boite else _etirer(src)


def pastille_type(src: Image.Image) -> Image.Image:
    """Pastille « ATTAQUE / DÉFENSE… » en bas : la pastille entière (forme + texte) est recollée à l'échelle uniforme ; les deux filets du haut sont étirés."""
    src = src.convert("RGBA")
    a = np.array(src)
    boite = _boite(a[..., 3], 900, src.height, a[..., 3] > 0)
    return objet_transparent(src, boite) if boite else _etirer(src)


def main(ancien: Path, cible: Path) -> None:
    for liste, fn in ((CADRES_DISQUES, None), (BANDEAUX, bandeau), (TYPES_POUVOIR, pastille_type)):
        for rel in liste:
            p = ancien / "images" / rel
            if not p.exists():
                continue
            src = Image.open(p)
            out = cadre_a_disques(src, rel) if fn is None else fn(src)
            (cible / "images" / rel).parent.mkdir(parents=True, exist_ok=True)
            out.save(cible / "images" / rel, optimize=True)
            print(rel, src.size, "->", out.size)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
