"""AVERTISSEMENT — outil propre au pack Warhammer Quest et à la V3.6 (dossier ref_v36). À ne PAS inclure dans une release publique du logiciel.

Étape P1 : rend les cartes « standard » et « événement » avec la V3.6 (référence) et avec le moteur YACM, puis compare pixel à pixel.

Usage : python tools/warhammer_v36/p1_compare.py [dossier_des_différences]
"""
import copy
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "warhammer_v36"))
sys.path.insert(0, str(ROOT / "ref_v36" / "WQ_CardMaker_V3.6" / "app"))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from wqcards.core import Data  # noqa: E402  (V3.6, référence)
from wqcards.render import render_card as ref_render  # noqa: E402
from migrate_v36 import migrate  # noqa: E402
from yacm_engine import Pack, draw, render_card  # noqa: E402


out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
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
pack.manifest["defauts"]["interligne_auto"] = False      # écart voulu (P6.F3) : interligne auto du pack ; la V3.6 a le rapport fixe
pack.manifest["defauts"].pop("marge", None)                  # écart voulu (P6.I5b) : marge des cartes, absente de la V3.6
for _s in pack.styles.values():
    _s.pop("marge", None)
for _t in pack.types:                       # écart voulu (P6.I6) : le bas suit la taille du texte principal et se coupe seul ; la V3.6 a une taille propre et des retours en dur
    if "bas" in pack.types[_t]["graphe"]:
        pack.types[_t]["graphe"]["bas"]["entrees"].update(suit_actif=False, deux_lignes_auto=False)
pack.types["evenement"]["graphe"]["bas"]["entrees"]["taille_max"] = 46      # écart voulu (P6.I6b) : le pied prend la plus grande taille possible ; la V3.6 plafonne à 46
for _t in pack.types.values():                  # écart voulu (pastille d'or) : valeur à taille et interlettrage par palier, comme les XCF d'origine ; la V3.6 la réduit seule jusqu'à 112 px
    for _n in _t["graphe"].values():
        if _n.get("noeud") in ("piece_or", "pieces_monstres"):
            _n.setdefault("entrees", {}).update(largeur_max=112, paliers=[])
draw.COUNT_DESCENDERS = False      # la V3.6 ignore les jambages (après le chargement du pack, qui lit son réglage)
# Évolutions voulues depuis la V3.6 (le pack a changé exprès) : on les neutralise pour garder la V3.6 comme référence de rendu.
#  - P3-C : l'ambiance des cartes événement est en italique (la V3.6 : droit) ; la zone Règles est affichée (états : voir la carte).
pack.types["evenement"]["graphe"]["flux"]["entrees"]["lore_italique"] = False
for e in pack.errors:
    print("PACK:", e)

LORE = "Alors que les guerriers entrent dans cette partie du donjon, le sol tremble, les murs vacillent et d'énormes blocs de pierre tombent du plafond. <b>Le donjon</b> s'écroule !"
REG = "<u>Règle</u> importante : lancez 1D6 pour chaque guerrier.\nDeuxième paragraphe un peu plus long pour forcer le retour à la ligne dans la zone."


def variants(c):
    yield "base", c
    for k, mut in (("pas", lambda c: c["actifs"].update(pastille=True)), ("res", lambda c: c["actifs"].update(restriction=True)),
                   ("pasres", lambda c: c["actifs"].update(pastille=True, restriction=True)),
                   ("nobord", lambda c: c["apparence"].update(bordures=None)),
                   ("sizes", lambda c: c["apparence"]["tailles"].update(titre=60, lore=40, regles=36, bas=30)),
                   ("libre", lambda c: c.update(restriction={"mode": "libre", "libre": "Texte libre\nsur deux lignes"})
                    or c["actifs"].update(restriction=True)),
                   ("noms", lambda c: c["restriction"].update(affichage="noms", classes=["B", "N"]) or c["actifs"].update(restriction=True))):
        cc = copy.deepcopy(c)
        mut(cc)
        yield k, cc


n = bad = 0
for sid, st in d.styles.items():
    if st["type"] not in ("carte_standard", "carte_evenement"):
        continue
    c = d.new_card(sid)
    c["textes"].update(titre="TITRE ÉLÉGANT D'ESSAI", haut="HAUT", bas="UTILISABLE UNE FOIS\nPAR AVENTURE", lore=LORE, regles=REG, pastille="250")
    o = d.make_image_object(c, "ILLUSTRATIONS/anneau_argent.png")
    o["x"], o["y"], o["echelle"] = 384, 700, 0.8
    c["objets"] = [o]
    cases = list(variants(c))
    c4 = copy.deepcopy(c)
    c4["textes"].update(lore="", regles="")
    cases.append(("notext", c4))
    c5 = copy.deepcopy(c)
    c5["textes"]["titre"] = "X" * 40
    cases.append(("longtitle", c5))
    o2 = copy.deepcopy(o)
    o2.update(contour=True, marge=20)
    c6 = copy.deepcopy(c)
    c6["objets"] = [o2]
    cases.append(("contour", c6))
    for vn, cc in cases:
        # Qt rend le bord des glyphes un peu différemment la toute première fois (cache de glyphes) : on compare « à chaud »
        ref_render(cc, d)
        a = ref_render(cc, d)
        mc = migrate(cc, d)
        draw.reset_caches()          # les polices de la V3.6 s'enregistrent paresseusement dans ce processus : on repart de caches vides
        render_card(mc, pack)
        b = render_card(mc, pack)
        n += 1
        same = a.size() == b.size() and bytes(a.constBits()) == bytes(b.constBits())
        if not same:
            bad += 1
            print("DIFF", sid, vn)
            if out:
                out.mkdir(parents=True, exist_ok=True)
                a.save(str(out / f"{sid}__{vn}__ref.png"))
                b.save(str(out / f"{sid}__{vn}__yacm.png"))
print(f"{n} cartes comparées, {bad} différence(s)")
sys.exit(1 if bad else 0)
