"""Impression, lot 3 : grille de feuille, miroir des versos, repères de coupe, PDF (imprimeur et feuille)."""
import os, subprocess, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor, QImage
app = QApplication([])
from yacm_engine import mise_en_page as mp, impression as imp
from yacm_engine.pack import Pack
from yacm_engine import styles as sty

# grille : A4 paysage 4×2 = 8 cartes de 70×100 mm avec 5 mm de marge ; portrait n'en place que 4 (2×2)
g = mp.grille((210, 297), (70, 100), 5)
assert (g["orientation"], g["colonnes"], g["lignes"], g["nombre"], g["page_mm"]) == ("paysage", 4, 2, 8, (297, 210)), g
assert g["origine_mm"] == (8.5, 5.0)
gp = mp.grille((210, 297), (70, 100), 5, "portrait")
assert (gp["colonnes"], gp["lignes"], gp["nombre"]) == (2, 2, 4)
assert mp.grille((210, 297), (60, 90), 5)["nombre"] == 9 or mp.grille((210, 297), (60, 90), 5)["nombre"] >= 8
assert mp.grille((210, 297), (70, 100), 15)["nombre"] < 8, "marge plus grande : moins de cartes"
assert mp.grille((100, 100), (70, 100), 5)["nombre"] == 0
assert mp.grille((297, 420), (70, 100), 5)["nombre"] > 8 and mp.grille((148, 210), (70, 100), 5)["nombre"] == 2

# axes de retournement
assert mp.axe_depuis_bord("paysage", "court") == "vertical" and mp.axe_depuis_bord("paysage", "long") == "horizontal"
assert mp.axe_depuis_bord("portrait", "long") == "vertical" and mp.axe_depuis_bord("portrait", "court") == "horizontal"

# miroir : 1-2-3-4 / 4-3-2-1 sur une rangée ; pour deux rangées, chaque verso est derrière son recto
g3 = {"colonnes": 3, "lignes": 2}
assert [mp.position_verso(i, g3, "vertical") for i in range(6)] == [2, 1, 0, 5, 4, 3]
assert [mp.position_verso(i, g3, "horizontal") for i in range(6)] == [3, 4, 5, 0, 1, 2]

# plan des pages
items = [(f"r{i}", f"d{i}") for i in range(10)]
pl = mp.pages(items, "feuille", {"colonnes": 4, "lignes": 2, "nombre": 8}, "vertical")
assert [p["cote"] for p in pl] == ["recto", "verso", "recto", "verso"] and len(pl[0]["cases"]) == 8 and len(pl[2]["cases"]) == 2
assert pl[1]["cases"][:4] == [("d0", 3), ("d1", 2), ("d2", 1), ("d3", 0)]
pi = mp.pages(items[:2], "imprimeur")
assert [(p["cote"], p["cases"][0][0]) for p in pi] == [("recto", "r0"), ("verso", "d0"), ("recto", "r1"), ("verso", "d1")]
assert [p["cote"] for p in mp.pages([("a", None), ("b", None)], "imprimeur")] == ["recto", "recto"], "aucun dos : rectos seuls"
mixte = mp.pages([("a", "x"), ("b", None)], "imprimeur")
assert [(p["cote"], len(p["cases"])) for p in mixte] == [("recto", 1), ("verso", 1), ("recto", 1), ("verso", 0)], "page blanche pour garder la parité recto/verso"

# repères de coupe : noir sur fond clair, blanc sur fond sombre, carte intacte
pl_c = imp.plan((768, 1152), (60, 90), 5, 300)
def fond(couleur):
    im = QImage(*pl_c["total"], QImage.Format_RGB32); im.fill(QColor(couleur)); return im
bx, by = pl_c["fond"]
def teintes(im):
    d = set()
    for x in range(bx, im.width() - bx, 2):
        for y in (by - 6, im.height() - by + 6):
            c = im.pixelColor(x, y); d.add((c.red(), c.green(), c.blue()))
    return d
clair = mp.reperes_de_coupe(fond("#f0e0b0"), pl_c["fond"], pl_c["ppm"])
assert (0, 0, 0) in teintes(clair) and (255, 255, 255) not in teintes(clair)
sombre = mp.reperes_de_coupe(fond("#000000"), pl_c["fond"], pl_c["ppm"])
assert (255, 255, 255) in teintes(sombre) and (0, 0, 0) in teintes(sombre), "tirets blancs en alternance avec le fond noir"
c = sombre.pixelColor(bx + 100, by + 100); assert (c.red(), c.green(), c.blue()) == (0, 0, 0)
fin = QImage(100, 100, QImage.Format_RGB32); fin.fill(QColor("#123456"))
assert mp.reperes_de_coupe(fin, (2, 2), (12.8, 12.8)) is fin, "fond perdu trop mince : rien"

# PDF réel : cartes du pack
pk = Pack(ROOT / "PACKS" / "warhammer_quest")
cartes = {"don": sty.new_card(pk, "evenement_donjon"), "sim": sty.new_card(pk, "evenement_simple")}
def image(cle):
    if cle.startswith("dos"):
        im = QImage(*pl_c["total"], QImage.Format_RGB32); im.fill(QColor("#203060")); return im
    return imp.rendre_pour_impression(cartes[cle], pk)[0]
tmp = Path(tempfile.mkdtemp())
def pdfinfo(f):
    out = subprocess.run(["pdfinfo", str(f)], capture_output=True, text=True).stdout
    return {k.strip(): v.strip() for k, v in (l.split(":", 1) for l in out.splitlines() if ":" in l)}
items = [("don", "dos"), ("sim", "dos"), ("don", "dos"), ("sim", "dos"), ("don", "dos")]
r = mp.ecrire_pdf(tmp / "a4.pdf", items, image, pl_c, "feuille", (210, 297), 5)
assert r["pages"] == 2 and r["par_feuille"] == 8 and r["orientation"] == "paysage", r
inf = pdfinfo(tmp / "a4.pdf")
wa, ha = [float(v) for v in inf["Page size"].replace("pts", "").split("(")[0].split(" x ")]
assert inf["Pages"] == "2" and abs(wa - 297 / 25.4 * 72) < 1.5 and abs(ha - 210 / 25.4 * 72) < 1.5, inf["Page size"]
r = mp.ecrire_pdf(tmp / "imp.pdf", items[:3], image, pl_c, "imprimeur")
inf = pdfinfo(tmp / "imp.pdf")
assert r["pages"] == 6 and inf["Pages"] == "6"
w, h = [float(v) for v in inf["Page size"].replace("pts", "").split("(")[0].split(" x ")]
assert abs(w - 70 / 25.4 * 72) < 1.5 and abs(h - 100 / 25.4 * 72) < 1.5, inf["Page size"]
r = mp.ecrire_pdf(tmp / "sans.pdf", [("don", None), ("sim", None)], image, pl_c, "imprimeur")
assert r["pages"] == 2
vu = []
mp.ecrire_pdf(tmp / "p.pdf", items[:2], image, pl_c, "imprimeur", progres=lambda n, t: vu.append((n, t)))
assert vu[-1] == (4, 4)
try:
    mp.ecrire_pdf(tmp / "x.pdf", items, image, pl_c, "feuille", (60, 60), 5); raise SystemExit("devait échouer")
except ValueError:
    pass
print("OK", (tmp / "a4.pdf").stat().st_size // 1024, "Ko")
