"""POC : mode de contour par image (auto / dessous / côté / gauche / droite / deux côtés), chaque image avec ses propres restrictions."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QRectF
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_engine.draw import ArtMask, MaskSet, layout_flow

W, H = 768, 1152
REGION = QRectF(14, 131, 740, 779)
TEXTE = ("Une fois par tour, tant que votre guerrier utilise cette épée, vous pouvez relancer une de ses attaques ratée. " * 6)
BLOCS = [{"paras": [[(TEXTE, False, False, False)]], "px": 34, "gap": 0}]


def boite(x0, x1, y0, y1):
    m = ArtMask(W, H)
    for y in range(y0, y1):
        m.rows[y] = (x0, x1)
    return m


def lignes(res, y0, y1):
    """Mots posés dont la ligne de base est dans [y0, y1] : liste de (x, x + largeur approximative)."""
    return [p.x for p in res.items if y0 <= p.y <= y1]


def jeu(*items):
    return MaskSet(list(items))


def mise_en_page(ms):
    return layout_flow(BLOCS, "Garamond", REGION, ms, 8, 1.1)


EPEE = boite(350, 420, 300, 600)                       # petite image centrée, 280 px libres de chaque côté
# auto : image au milieu = lignes dessous
r = mise_en_page(jeu((EPEE, "auto", 8)))
assert not lignes(r, 320, 580), "auto : aucune ligne à hauteur de l'image"
# dessous : idem
assert not lignes(mise_en_page(jeu((EPEE, "dessous", 8))), 320, 580)
# gauche : texte seulement à gauche de l'image
x = lignes(mise_en_page(jeu((EPEE, "gauche", 8))), 320, 580)
assert x and max(x) < 350, "gauche : tout le texte est à gauche de l'image"
# droite
x = lignes(mise_en_page(jeu((EPEE, "droite", 8))), 320, 580)
assert x and min(x) > 420, "droite : tout le texte est à droite de l'image"
# côté : côté le plus large (ici égal -> droite ou gauche, mais d'un seul côté)
x = lignes(mise_en_page(jeu((EPEE, "cote", 8))), 320, 580)
assert x and (max(x) < 350 or min(x) > 420)
# deux côtés : du texte des deux côtés, à la même hauteur, jamais sur l'image
r = mise_en_page(jeu((EPEE, "deux", 8)))
x = lignes(r, 320, 580)
assert any(v < 350 for v in x) and any(v > 420 for v in x), "deux côtés : texte à gauche ET à droite"
assert not any(350 - 8 < v < 420 + 8 for v in x), "rien sur l'image"
# deux côtés : tout le texte est placé, dans l'ordre de lecture (les mots de la ligne de gauche précèdent ceux de la droite)
sans = mise_en_page(None)
assert len(r.items) == len(sans.items) and r.fits
ordre = [p.text for p in r.items]
assert ordre == [p.text for p in sans.items], "l'ordre des mots est conservé"
assert r.bottom < mise_en_page(jeu((EPEE, "dessous", 8))).bottom, "deux côtés prend moins de place que dessous"

# chaque image pose ses propres restrictions : une image à gauche (texte à droite) + une à droite (texte à gauche) laissent un couloir central
A, B = boite(14, 200, 300, 600), boite(560, 754, 300, 600)
r = mise_en_page(jeu((A, "droite", 8), (B, "gauche", 8)))
x = lignes(r, 320, 580)
assert x and all(208 <= v < 560 for v in x), "couloir central entre deux images"
# modes différents : A « dessous » bloque toutes les lignes à sa hauteur, même si B laisse de la place
r = mise_en_page(jeu((A, "dessous", 8), (B, "gauche", 8)))
assert not lignes(r, 320, 580)
# compatibilité : un ArtMask seul se comporte comme avant (tests existants) ; mode inconnu = auto
from yacm_engine.draw import build_mask, MODES_CONTOUR
assert "deux" in MODES_CONTOUR and build_mask([], None, W, H) == (None, 0.0)
print("ok modes de contour")
