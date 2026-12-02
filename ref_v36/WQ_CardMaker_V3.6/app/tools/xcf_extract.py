"""Extrait tous les calques d'un fichier GIMP .xcf (v10 à v19, 8 bits, RLE) en PNG.

    python xcf_extract.py fichier.xcf dossier_sortie

Les calques de texte sont exportés tels qu'ils sont rendus (pixels). Les noms de calques
deviennent les noms de fichiers. Utile pour récupérer fonds, bordures, médaillons d'un nouveau template.
"""
import re
import struct
import sys
from pathlib import Path

from PIL import Image


def extract(path: str, out_dir: str):
    b = Path(path).read_bytes()
    ver = int(b[10:13])
    big = ver >= 11                                  # pointeurs 64 bits à partir de la v11
    u32 = lambda o: struct.unpack(">I", b[o:o + 4])[0]
    ptr = (lambda o: (struct.unpack(">Q", b[o:o + 8])[0], o + 8)) if big else (lambda o: (u32(o), o + 4))

    def props(o):
        out = {}
        while True:
            t, ln = u32(o), u32(o + 4)
            o += 8
            if t == 0:
                return out, o
            out[t] = b[o:o + ln]
            o += ln

    o = 30 if ver >= 4 else 26                       # largeur, hauteur, type, (précision), propriétés
    img_props, o = props(o)
    layers = []
    while True:
        p, o = ptr(o)
        if p == 0:
            break
        layers.append(p)

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    used = {}
    for lp in layers:
        w, h, t = struct.unpack(">III", b[lp:lp + 12])
        n = u32(lp + 12)
        name = b[lp + 16:lp + 16 + n - 1].decode("utf8", "replace")
        _, o2 = props(lp + 16 + n)
        hp, _ = ptr(o2)
        bpp = {0: 3, 1: 4, 2: 1, 3: 2}.get(t)
        if not bpp or bpp == 1 or w * h == 0:
            continue
        lvl, _ = ptr(hp + 12)
        tp = lvl + 8
        img = Image.new("RGBA", (w, h))
        tx = (w + 63) // 64
        for i in range((tx * ((h + 63) // 64))):
            tile, tp = ptr(tp)
            if tile == 0:
                break
            x0, y0 = (i % tx) * 64, (i // tx) * 64
            tw, th = min(64, w - x0), min(64, h - y0)
            # chaque canal est compressé séparément, à la suite
            pos = tile
            planes = []
            for _c in range(bpp):
                data = bytearray()
                while len(data) < tw * th:
                    v = b[pos]
                    pos += 1
                    if v <= 126:
                        data += bytes([b[pos]]) * (v + 1)
                        pos += 1
                    elif v == 127:
                        ln = struct.unpack(">H", b[pos:pos + 2])[0]
                        data += bytes([b[pos + 2]]) * ln
                        pos += 3
                    elif v == 128:
                        ln = struct.unpack(">H", b[pos:pos + 2])[0]
                        data += b[pos + 2:pos + 2 + ln]
                        pos += 2 + ln
                    else:
                        ln = 256 - v
                        data += b[pos:pos + ln]
                        pos += ln
                planes.append(bytes(data[:tw * th]))
            for k in range(tw * th):
                px = tuple(pl[k] for pl in planes)
                if bpp == 3:
                    px += (255,)
                elif bpp == 2:
                    px = (px[0], px[0], px[0], px[1])
                img.putpixel((x0 + k % tw, y0 + k // tw), px)
        stem = re.sub(r"[^\w\-]+", "_", name).strip("_") or "calque"
        used[stem] = used.get(stem, 0) + 1
        fn = stem if used[stem] == 1 else f"{stem}_{used[stem]}"
        img.save(out / f"{fn}.png")
        print(f"{fn}.png  {w}x{h}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    extract(sys.argv[1], sys.argv[2])
