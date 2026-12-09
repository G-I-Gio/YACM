"""Pastille d'or (pack Warhammer) : le texte reprend les calques d'origine des XCF — Arial Black sans gras artificiel, interlettrage serré, palier de taille et de position
selon la longueur de la valeur. Les cadres des trois lignes (VAUT, valeur, OR) sont mesurés sur les calques « valeur d'or » de vos XCF (coordonnées relatives à la pièce
de 145 × 145), à 2 px près ; la mise en page d'avant reste disponible (`paliers` vide) ; la pièce des monstres a les mêmes réglages."""
import importlib.util, json, os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QPainter
app = QApplication.instance() or QApplication([])
from yacm_engine.draw import families

NOEUDS = ROOT / "PACKS" / "warhammer_quest" / "noeuds"
spec = importlib.util.spec_from_file_location("piece_or_rendu", NOEUDS / "piece_or" / "rendu.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
defs = {k: v["defaut"] for k, v in json.loads((NOEUDS / "piece_or" / "noeud.json").read_text(encoding="utf-8"))["entrees"].items()}
CLES = ("police", "police_secours", "etirement_secours", "largeur_max", "lignes", "paliers")
PAS = {k: defs[k] for k in CLES}


class SansImage:
    def image(self, _):
        return None


def dessiner(val, **pas):
    im = QImage(145, 145, QImage.Format_ARGB32)
    im.fill(0)
    p = QPainter(im)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    mod.draw_coin(p, SansImage(), {**PAS, **pas}, "x", 0, 0, val)
    p.end()
    def opaque(x, y):
        return im.pixelColor(x, y).alpha() > 160
    rows = [y for y in range(145) if any(opaque(x, y) for x in range(145))]
    lignes, debut, prec = [], None, None
    for r in rows:
        if debut is None:
            debut = r
        elif r - prec > 1:
            lignes.append((debut, prec)); debut = r
        prec = r
    if debut is not None:
        lignes.append((debut, prec))
    out = []
    for a0, a1 in lignes:
        cols = [x for x in range(145) if any(opaque(x, y) for y in range(a0, a1 + 1))]
        out.append((a0, a1, cols[0], cols[-1]))
    return out


def proche(mesure, attendu, tol=2):
    return len(mesure) == len(attendu) and all(abs(m - a) <= tol for ligne_m, ligne_a in zip(mesure, attendu) for m, a in zip(ligne_m, ligne_a))


ARIAL = "Arial Black" in families()          # les mesures 1 à 4 viennent des calques d'origine, en Arial Black : sans cette police elles sont ignorées (le reste tourne toujours)
if ARIAL:

    # 1. palier choisi selon la longueur de la valeur
    assert [mod.palier(PAS["paliers"], n)[1:3] for n in (1, 3, 4, 5, 6, 7, 8, 12)] == [[50, 0], [50, 0], [50, -1], [50, -1], [39, -4], [39, -4], [32, -4], [32, -4]]

    # 2. cadres (y haut, y bas, x gauche, x droit) des trois lignes, mesurés sur les calques d'origine des XCF
    ATTENDU = {
        "100": [(30, 54, 20, 122), (57, 94, 26, 118), (96, 120, 45, 99)],
        "40/20": [(30, 54, 21, 121), (57, 94, 2, 140), (96, 120, 46, 98)],
        "500/200": [(30, 54, 26, 116), (63, 90, 2, 141), (100, 124, 47, 97)],
        "1000/400": [(30, 54, 26, 116), (61, 83, 10, 134), (90, 114, 47, 97)],
    }
    for val, attendu in ATTENDU.items():
        mesure = dessiner(val)
        assert proche(mesure, attendu), (val, mesure, attendu)

    # 3. valeur plus longue que tous les paliers : elle rapetisse pour rester dans la pièce ; valeur vide ou balisée : rien ne casse
    for val in ("12345/6789", "9" * 20):
        m = dessiner(val)
        assert len(m) == 3 and m[1][3] - m[1][2] + 1 <= PAS["largeur_max"], (val, m)
    assert len(dessiner("")) == 2                                     # VAUT et OR seuls
    assert dessiner("<b>300/100</b>") == dessiner("300/100")

    # 4. l'ancienne mise en page est toujours là : sans palier, valeur réduite jusqu'à `largeur_max` (112), gras, pas d'interlettrage
    ancien = dessiner("200/100", paliers=[], largeur_max=112)
    assert len(ancien) == 3 and ancien[1][3] - ancien[1][2] + 1 <= 112 and ancien != dessiner("200/100")

# 5. la pièce des monstres a les mêmes réglages que la pastille
monstres = {k: v["defaut"] for k, v in json.loads((NOEUDS / "pieces_monstres" / "noeud.json").read_text(encoding="utf-8"))["entrees"].items()}
assert {k: monstres[k] for k in CLES} == PAS

# 6. la pastille du type standard n'écrase plus les réglages du nœud
standard = json.loads((ROOT / "PACKS" / "warhammer_quest" / "types" / "standard.json").read_text(encoding="utf-8"))
assert "entrees" not in standard["graphe"]["pastille"], standard["graphe"]["pastille"]

# 7. police de secours (Arial Black absente, simulée par une police inexistante) : rendu propre, centré, dans la pièce, avec ou sans paliers
for val in ("100", "40/20", "500/200", "1000/400", "9" * 20):
    for pas in ({}, {"paliers": []}):
        m = dessiner(val, police="Police Introuvable YACM", **pas)
        assert len(m) == 3, (val, pas, m)
        assert all(0 <= l[2] and l[3] <= 144 for l in m), (val, pas, m)                                   # rien ne déborde de la pièce
        assert all(m[i][1] < m[i + 1][0] for i in range(2)), (val, pas, m)                                # les trois lignes ne se chevauchent pas
        centre = [(l[2] + l[3]) / 2 for l in m]
        assert all(abs(c - 72) <= 8 for c in centre), (val, pas, centre)
        assert m[1][3] - m[1][2] + 1 <= PAS["largeur_max"] + 2, (val, pas, m)
if not ARIAL:
    print("IGNORÉ (partiel) : police Arial Black absente, mesures sur les calques d'origine non vérifiées ; le reste, police de secours comprise, est vérifié"); raise SystemExit(77)
print("OK test_pastille_or")
