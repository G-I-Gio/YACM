"""AVERTISSEMENT — outil propre au pack Warhammer Quest et à la V3.6 (dossier ref_v36). À ne PAS inclure dans une release publique du logiciel.

Étape P4/P5 : fiches de monstre / bestiaire, pièces, pouvoirs — rendu V3.6 (référence) contre moteur YACM, pixel à pixel.

Usage : python tools/warhammer_v36/p4_compare.py [dossier_des_différences]
"""
import copy
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools" / "warhammer_v36"))
sys.path.insert(0, str(ROOT / "ref_v36" / "WQ_CardMaker_V3.6" / "app"))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from wqcards.core import Data  # noqa: E402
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
for _t in pack.types.values():                  # écart voulu (pastille d'or) : valeur à taille et interlettrage par palier, comme les XCF d'origine ; la V3.6 la réduit seule jusqu'à 112 px
    for _n in _t["graphe"].values():
        if _n.get("noeud") in ("piece_or", "pieces_monstres"):
            _n.setdefault("entrees", {}).update(largeur_max=112, paliers=[])
draw.COUNT_DESCENDERS = False      # la V3.6 ignore les jambages (après le chargement du pack, qui lit son réglage)

STATS = dict(pv="3", mouvement="4", combat="3", tir="-", force="3", endurance="4", initiative="2", attaques="1", armure="1", dommages="2")
LONG = "Règle <b>spéciale</b> : le monstre ignore la première blessure.\n" + "Un paragraphe très long pour faire réduire la taille du texte. " * 14


def mon(nom="", combat="3", or_="", **kw):
    m = d.new_monster()
    m.update(nom=nom, **{"or": or_})
    m["stats"].update(STATS, combat=combat)
    m.update(kw)
    return m


def cases(c):
    yield "vide", c
    k = copy.deepcopy(c); k["monstres"] = [mon("Snotling", or_="25")]
    k["textes"].update(titre="SNOTLING", regles="Il <b>fuit</b> si seul.")
    yield "mono_or", k
    for combat in ("1", "5", "10", "11", "", "3+"):
        z = copy.deepcopy(k); z["monstres"] = [mon("Gobelin", combat=combat)]
        yield f"mono_combat_{combat or 'vide'}", z
    z = copy.deepcopy(k); z["monstres"] = [mon("Gobelin", toucher_auto=False, toucher=list("1234567890"))]
    yield "mono_manuel", z
    z = copy.deepcopy(k); z["monstres"][0]["stats"]["pv"] = "123456789012345678"
    yield "mono_stat_large", z
    z = copy.deepcopy(k); z["monstres"] = [mon("Gobelin des collines de la mort", or_="10"), mon("Orque", combat="4", or_="")]
    yield "multi", z
    z = copy.deepcopy(z); z["monstres"][1]["or"] = "120"
    yield "multi_deux_ors", z
    z = copy.deepcopy(z); z["monstres"][0]["or"] = ""
    yield "multi_or_second", z
    z = copy.deepcopy(k); z["textes"]["regles"] = LONG
    yield "regles_longues_or", z
    z2 = copy.deepcopy(z); z2["monstres"][0]["or"] = ""
    yield "regles_longues", z2
    z = copy.deepcopy(k); z["textes"]["regles"] = LONG
    z["apparence"]["tailles"]["regles"] = 30
    z["apparence"]["couleurs"]["regles"] = {"type": "couleur", "couleur": "#aa0000"}
    yield "regles_taille_couleur", z
    z = copy.deepcopy(k); z["textes"]["titre"] = "X" * 40
    yield "titre_long", z
    z = copy.deepcopy(k); z["apparence"]["degrade_bas"]["actif"] = not z["apparence"]["degrade_bas"]["actif"]
    yield "degrade_inverse", z
    z = copy.deepcopy(k); z["apparence"]["fond"] = {"type": "couleur", "couleur": "#336699"}
    yield "fond_couleur", z
    o = d.make_image_object(c, "ILLUSTRATIONS/anneau_argent.png")
    o["x"], o["y"], o["echelle"] = 384, 700, 0.8
    z = copy.deepcopy(k); z["objets"] = [o]
    yield "objet", z
    z = copy.deepcopy(k); z["objets"] = [dict(o, contour=True, marge=20)]; z["textes"]["regles"] = LONG
    yield "objet_contour", z
    if c["type"] == "fiche_bestiaire":
        for lvl in (1, 2, 5, 9, 10):
            z = copy.deepcopy(k); z["niveau"] = lvl
            yield f"niveau_{lvl}", z


def cases_texte(c):
    """Pièces et pouvoirs : titre + ambiance + règles, objets, tailles et états."""
    c["textes"].update(titre="SALLE DES OSSEMENTS", lore="Une <b>odeur</b> de moisi flotte dans l'air.", regles="<u>Règle</u> : lancez 1D6.\nDeuxième ligne.")
    yield "base", copy.deepcopy(c)
    z = copy.deepcopy(c); z["textes"].update(lore="", regles="")
    yield "sans_texte", z
    z = copy.deepcopy(c); z["textes"]["lore"] = ""
    yield "sans_lore", z
    z = copy.deepcopy(c); z["textes"]["regles"] = LONG
    yield "regles_longues", z
    z = copy.deepcopy(c); z["textes"]["titre"] = "TITRE TRÈS LONG QUI DOIT\nPASSER SUR DEUX LIGNES"
    yield "titre_2_lignes", z
    z = copy.deepcopy(c); z["textes"]["titre"] = "X" * 40
    yield "titre_long", z
    z = copy.deepcopy(c); z["apparence"]["tailles"].update(titre=40, lore=30, regles=28)
    yield "tailles", z
    z = copy.deepcopy(c); z["apparence"]["fond"] = {"type": "couleur", "couleur": "#224466"}
    yield "fond_couleur", z
    o = d.make_image_object(c, "ILLUSTRATIONS/anneau_argent.png")
    o["x"], o["y"], o["echelle"] = 384, 700, 0.8
    z = copy.deepcopy(c); z["objets"] = [o]
    yield "objet", z
    z = copy.deepcopy(c); z["objets"] = [dict(o, contour=True, marge=20)]; z["textes"]["regles"] = LONG
    yield "objet_contour", z
    if c["type"] == "carte_pouvoir":
        for tp in ("soins", "attaque", "defense", "special"):
            for lvl in (1, 6, 12):
                z = copy.deepcopy(c); z["donnees"] = {"type": {"choix": tp}, "niveau": {"choix": lvl}}
                yield f"pouvoir_{tp}_{lvl}", z


def sans_pastille(img):
    """Écart voulu (P6.S1) : la pastille de niveau des sorts est maintenant dessinée (Arial Black) et non plus un médaillon image par niveau ;
    on la masque dans les deux rendus pour comparer tout le reste de la carte."""
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QPainter
    img = img.copy()
    q = QPainter(img)
    q.fillRect(QRect(55, 50, 170, 165), QColor("#000000"))
    q.end()
    return img


n = bad = 0
for sid, st in d.styles.items():
    if st["type"] not in ("fiche_monstre", "fiche_bestiaire", "carte_piece", "carte_pouvoir"):
        continue
    gen = cases if st["type"].startswith("fiche") else cases_texte
    for vn, cc in gen(d.new_card(sid)):
        ref_render(cc, d)
        if "degrade" in sid and vn.startswith("objet"):      # écart voulu (depuis P6.E4e-bis) : l'illustration passe devant le dégradé inférieur (V3.6 : derrière)
            continue
        a = ref_render(cc, d)
        mc = migrate(cc, d)
        if st["type"] == "carte_piece":                         # écart voulu depuis P6.E4h : taille max du titre des pièces 90 px (V3.6 : 64)
            mc["valeurs"]["titre.taille_max"] = 64
        draw.reset_caches()
        render_card(mc, pack)
        b = render_card(mc, pack)
        if st["type"] == "carte_pouvoir":
            a, b = sans_pastille(a), sans_pastille(b)
        n += 1
        if not (a.size() == b.size() and bytes(a.constBits()) == bytes(b.constBits())):
            bad += 1
            print("DIFF", sid, vn)
            if out:
                out.mkdir(parents=True, exist_ok=True)
                a.save(str(out / f"{sid}__{vn}__ref.png"))
                b.save(str(out / f"{sid}__{vn}__yacm.png"))
print(f"{n} cartes comparées, {bad} différence(s)")
sys.exit(1 if bad else 0)
