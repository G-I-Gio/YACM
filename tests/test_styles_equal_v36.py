"""new_card(style) de YACM doit se rendre comme new_card(style) de la V3.6 (vérifie la conversion des styles)."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "warhammer_v36"))
sys.path.insert(0, str(ROOT / "ref_v36" / "WQ_CardMaker_V3.6" / "app"))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from wqcards.core import Data  # noqa: E402
from wqcards.render import render_card as ref_render  # noqa: E402
from migrate_v36 import TYPES  # noqa: E402
from yacm_engine import Pack, draw, render_card  # noqa: E402

from yacm_engine.styles import new_card  # noqa: E402

d = Data(root=ROOT / "ref_v36" / "WQ_CardMaker_V3.6" / "DATA", user=tempfile.mkdtemp())
sys.path.insert(0, str(ROOT / "tests"))
from pack_768 import dossier_pack_768  # noqa: E402
pack = Pack(dossier_pack_768(), allow_code=True)                              # les comparaisons avec la V3.6 se font au format d'origine (768×1152)

# écart voulu (P6.I5d) : cadre noir de l'Événement Donjon refait ; on garde celui de la V3.6 pour la comparaison (couche d'images prioritaire)
import shutil as _sh
_couche = Path(tempfile.mkdtemp())
(_couche / "images" / "FONDS").mkdir(parents=True)
_sh.copy(ROOT / "ref_v36" / "WQ_CardMaker_V3.6" / "DATA" / "FONDS" / "evenement_cadre.png", _couche / "images" / "FONDS" / "evenement_cadre.png")
pack.layers = [_couche, *pack.layers]
for _s in pack.styles.values():
    _s.pop("marge", None)                                   # écart voulu (P6.I5) : marge de 10 px des événements, absente de la V3.6
pack.manifest["defauts"]["interligne_auto"] = False      # écart voulu (P6.F3) : interligne auto du pack ; la V3.6 a le rapport fixe
pack.manifest["defauts"].pop("marge", None)                  # écart voulu (P6.I5b) : marge par défaut du pack, absente de la V3.6
for _t in pack.types:                       # écart voulu (P6.I6) : le bas suit la taille du texte principal et se coupe seul ; la V3.6 a une taille propre et des retours en dur
    if "bas" in pack.types[_t]["graphe"]:
        pack.types[_t]["graphe"]["bas"]["entrees"].update(suit_actif=False, deux_lignes_auto=False)
pack.types["evenement"]["graphe"]["bas"]["entrees"]["taille_max"] = 46      # écart voulu (P6.I6b) : le pied prend la plus grande taille possible ; la V3.6 plafonne à 46
for _t in pack.types.values():                  # écart voulu (pastille d'or) : valeur à taille et interlettrage par palier, comme les XCF d'origine ; la V3.6 la réduit seule jusqu'à 112 px
    for _n in _t["graphe"].values():
        if _n.get("noeud") in ("piece_or", "pieces_monstres"):
            _n.setdefault("entrees", {}).update(largeur_max=112, paliers=[])
draw.COUNT_DESCENDERS = False      # la V3.6 ignore les jambages : on désactive la correction pour comparer (après le chargement : le pack la réinitialise)
def _masque(img):
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QPainter
    img = img.copy()
    q = QPainter(img)
    q.fillRect(QRect(55, 50, 170, 165), QColor("#000000"))
    q.end()
    return img


bad = n = 0
for sid, st in d.styles.items():
    if st["type"] not in TYPES:
        continue
    c3 = d.new_card(sid)
    c4 = new_card(pack, sid)
    if sid == "pouvoir_parchemin":                   # écart voulu depuis P6.E4g-bis : le titre des sorts est en CasablancaAntique (V3.6 : Garamond)
        c4["valeurs"]["titre.police"] = "Garamond"
    if sid.startswith("piece_"):                     # écart voulu depuis P6.E4h : taille max du titre des pièces portée de 64 à 90 px (V3.6 : 64)
        c4["valeurs"]["titre.taille_max"] = 64
    if c3.get("textes", {}).get("bas") is not None:
        c4["valeurs"]["bas.texte"] = c3["textes"]["bas"]           # retours à la ligne de la V3.6 conservés pour la comparaison
    ref_render(c3, d)
    draw.reset_caches()
    render_card(c4, pack)
    a, b = ref_render(c3, d), render_card(c4, pack)
    if sid == "pouvoir_parchemin":                   # écart voulu (P6.S1) : la pastille de niveau est maintenant dessinée ; on la masque dans les deux rendus
        a, b = (_masque(x) for x in (a, b))
    n += 1
    if bytes(a.constBits()) != bytes(b.constBits()):
        bad += 1
        print("DIFF", sid)
print(n, "styles,", bad, "différence(s)")
sys.exit(1 if bad else 0)
