"""Lot G2 (généricité) : seuils de mise en page proportionnels à la largeur de la carte (ou fixés par le pack), réglage « jambages » côté pack."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QRectF
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_engine import Pack, draw
from yacm_engine.draw import ArtMask, layout_flow, seuils_mise_en_page

# 1. valeurs en pixels inchangées sur le format d'origine (largeur 768), proportionnelles ailleurs, surchargeables par le pack
s = seuils_mise_en_page(768)
assert (round(s["milieu_min"]), round(s["ligne_min"]), round(s["colonne_min"]), s["gain_cote"]) == (120, 150, 160, 1.15), s
s2 = seuils_mise_en_page(1536); assert abs(s2["milieu_min"] - 240) < 1 and abs(s2["ligne_min"] - 300) < 1
s3 = seuils_mise_en_page(750, {"milieu_min": 90, "gain_cote": 1.3, "ligne_min": -5, "colonne_min": "x", "inconnu": 1})
assert s3["milieu_min"] == 90 and s3["gain_cote"] == 1.3 and abs(s3["ligne_min"] - 750 * 0.1953125) < 1e-6 and "inconnu" not in s3, s3

# 2. la décision « image au milieu » suit la largeur de la carte : même carte agrandie ×2 → même décision
TEXTE = "Un texte assez long pour remplir plusieurs lignes de la zone de mise en page. " * 12
def decision(echelle, libre):
    W, H = int(768 * echelle), int(1152 * echelle)
    m = ArtMask(W, H)
    for y in range(int(300 * echelle), int(600 * echelle)):
        m.rows[y] = (int(14 * echelle + libre * echelle), int(754 * echelle - libre * echelle))
    region = QRectF(14 * echelle, 131 * echelle, 740 * echelle, 779 * echelle)
    sv = seuils_mise_en_page(W)
    r = layout_flow([{"paras": [[(TEXTE, False, False, False)]], "px": int(34 * echelle), "gap": 0}], "Arial", region, m, 0, 1.1, seuils=sv)
    return r.milieu
for libre in (110, 125):
    assert decision(1, libre) == decision(2, libre) == decision(0.5, libre) == (libre >= 120), libre

# 3. réglage « jambages » : lu dans pack.json (defauts.compter_jambages), vrai par défaut ; le rechargement le réapplique
src = ROOT / "exemples" / "cartes_classiques"
tmp = Path(tempfile.mkdtemp()); d = tmp / "p"; shutil.copytree(src, d)
pj = d / "pack.json"; m = json.load(open(pj))
Pack(d); assert draw.COUNT_DESCENDERS is True
m["defauts"]["compter_jambages"] = False; json.dump(m, open(pj, "w")); Pack(d); assert draw.COUNT_DESCENDERS is False
m["defauts"].pop("compter_jambages"); json.dump(m, open(pj, "w")); Pack(d); assert draw.COUNT_DESCENDERS is True
print("G2 OK")
