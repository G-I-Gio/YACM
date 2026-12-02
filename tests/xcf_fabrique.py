"""Fabrique de petits fichiers XCF v019 (pour les tests : aucun fichier GIMP réel n'est nécessaire)."""
import struct


def u32(n): return struct.pack(">I", n)
def u64(n): return struct.pack(">Q", n)


def chaine(s):
    b = s.encode("utf-8") + b"\0"
    return u32(len(b)) + b


def prop(t, data=b""): return u32(t) + u32(len(data)) + data


def rle(plan: bytes) -> bytes:
    """Encodeur RLE de GIMP (répétitions courtes et longues, séries de littéraux courtes et longues)."""
    out, i, n = bytearray(), 0, len(plan)
    while i < n:
        j = i
        while j < n and plan[j] == plan[i] and j - i < 300:
            j += 1
        run = j - i
        if run >= 3:
            if run <= 127:
                out += bytes([run - 1, plan[i]])
            else:
                out += bytes([127, run >> 8, run & 255, plan[i]])
            i = j
            continue
        k = i
        while k < n and k - i < 200 and not (k + 2 < n and plan[k] == plan[k + 1] == plan[k + 2]):
            k += 1
        lit = plan[i:max(k, i + 1)]
        if len(lit) <= 127:
            out += bytes([256 - len(lit)]) + lit
        else:
            out += bytes([128, len(lit) >> 8, len(lit) & 255]) + lit
        i += len(lit)
    return bytes(out)


def hierarchie(w, h, rgba: bytes, compression=1):
    """Octets de la hiérarchie + niveau + tuiles ; renvoie (octets, position relative du début)."""
    tx, ty = (w + 63) // 64, (h + 63) // 64
    tuiles = []
    for ti in range(tx * ty):
        x0, y0 = (ti % tx) * 64, (ti // tx) * 64
        tw, th = min(64, w - x0), min(64, h - y0)
        if compression == 1:
            plans = []
            for c in range(4):
                plans.append(rle(bytes(rgba[((y0 + yy) * w + x0 + xx) * 4 + c] for yy in range(th) for xx in range(tw))))
            tuiles.append(b"".join(plans))
        else:
            tuiles.append(b"".join(bytes(rgba[((y0 + yy) * w + x0) * 4:((y0 + yy) * w + x0 + tw) * 4]) for yy in range(th)))
    return tuiles


POLICE_CALQUE = None        # famille de la police définie pour tout le calque texte (attribut `font` du parasite, hors table `markupfont`)
POLICES = {}                # « font135 » -> famille : table `markupfont` du parasite (GIMP 3), pour les calques dont le markup cite ces identifiants


def texte_parasite(markup: str) -> bytes:
    s = markup.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    table = "".join('(markupfont "%s"\n (font (fonthash "0") (fullname "%s") (family "%s") (style "Regular") (psname "%s")))\n' % (k, v, v, v)
                    for k, v in POLICES.items() if k in markup)
    police = ('(font "GimpFont" (fonthash "0") (fullname "%s") (family "%s") (style "Regular") (psname "%s")) (font-size 20.0)' % ((POLICE_CALQUE,) * 3)
              if POLICE_CALQUE else '(font "GimpFont")')
    data = ('(markup "%s")\n%s%s' % (s, table, police)).encode("utf-8") + b"\0"
    return chaine("gimp-text-layer") + u32(1) + u32(len(data)) + data


class Calque:
    def __init__(self, nom, x=0, y=0, w=0, h=0, visible=True, groupe=False, chemin=None, markup=None, rgba=None):
        self.nom, self.x, self.y, self.w, self.h = nom, x, y, w, h
        self.visible, self.groupe, self.chemin, self.markup, self.rgba = visible, groupe, chemin, markup, rgba


def fabriquer(largeur, hauteur, calques, compression=1) -> bytes:
    entete = b"gimp xcf v019\0" + u32(largeur) + u32(hauteur) + u32(0) + u32(150)
    entete += prop(17, bytes([compression])) + prop(0)
    corps_calques = []
    for c in calques:
        corps_calques.append(c)
    # on calcule les positions à la fin : d'abord la table des pointeurs de calques, puis chaque calque + sa hiérarchie
    base = len(entete) + 8 * (len(calques) + 1) + 8                   # table des calques + pointeur de canaux (0)
    blocs, pos = [], base
    for c in calques:
        props = prop(8, u32(1 if c.visible else 0)) + prop(15, struct.pack(">ii", c.x, c.y))
        if c.groupe:
            props += prop(29)
        if c.chemin:
            props += prop(30, b"".join(u32(i) for i in c.chemin))
        if c.markup is not None:
            props += prop(21, texte_parasite(c.markup))
        props += prop(0)
        tete = u32(c.w) + u32(c.h) + u32(1) + chaine(c.nom) + props
        longueur_calque = len(tete) + 16
        if c.rgba is None or c.groupe:
            bloc = tete + u64(0) + u64(0)
        else:
            tuiles = hierarchie(c.w, c.h, c.rgba, compression)
            pos_h = pos + longueur_calque
            niveau_pos = pos_h + 12 + 8 + 8
            hier = u32(c.w) + u32(c.h) + u32(4) + u64(pos_h + 12 + 8 + 8 - 0) + u64(0)
            niveau_pos = pos_h + len(hier)
            debut_tuiles = niveau_pos + 8 + 8 * (len(tuiles) + 1)
            ptrs, p = b"", debut_tuiles
            for t in tuiles:
                ptrs += u64(p)
                p += len(t)
            niveau = u32(c.w) + u32(c.h) + ptrs + u64(0)
            hier = u32(c.w) + u32(c.h) + u32(4) + u64(niveau_pos) + u64(0)
            bloc = tete + u64(pos_h) + u64(0) + hier + niveau + b"".join(tuiles)
        blocs.append(bloc)
        pos += len(bloc)
    table, p = b"", base
    for b in blocs:
        table += u64(p)
        p += len(b)
    return entete + table + u64(0) + u64(0) + b"".join(blocs)


def rgba_uni(w, h, couleur, alpha=255):
    return bytes([*couleur, alpha]) * (w * h)


def markup(texte, gras=False, italique=False, taille=None, couleur=None):
    t = texte.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if gras:
        t = f"<b>{t}</b>"
    if italique:
        t = f"<i>{t}</i>"
    attrs = (f' size="{int(taille * 1024)}"' if taille else "") + (f' foreground="{couleur}"' if couleur else "")
    return f'<markup><span{attrs}>{t}</span></markup>'


def markup_multi(morceaux, taille=None):
    """[(texte, gras, italique), …] -> un seul markup GIMP avec plusieurs passages mis en forme."""
    out = ""
    for texte, gras, italique in morceaux:
        t = texte.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        t = f"<b>{t}</b>" if gras else t
        t = f"<i>{t}</i>" if italique else t
        out += t
    attrs = f' size="{int(taille * 1024)}"' if taille else ""
    return f"<markup><span{attrs}>{out}</span></markup>"
