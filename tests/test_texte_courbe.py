"""Texte courbé : géométrie pure (conventions, orientations, côté, centre hors carte) puis rendu par le moteur (taille auto, débordement, liens, valeurs invalides)."""
import json, math, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from yacm_engine import texte_courbe as G

# ---------------------------------------------------------------------------------------------------- géométrie
def proche(a, b, tol=1e-6):
    return abs(a - b) <= tol

TROIS = [(0, 10), (10, 10), (20, 10)]                                         # trois blocs de 10 px collés, longueur 30
for orientation, attendu in ((0, (100, 0)), (90, (200, 100)), (180, (100, 200)), (270, (0, 100))):
    x, y, a = G.positions(TROIS, 100, 100, 100, orientation)[1]               # le bloc du milieu est sur la direction d'orientation
    assert proche(x, attendu[0]) and proche(y, attendu[1]) and proche((a - orientation) % 360, 0), (orientation, x, y, a)
g, m, d = G.positions(TROIS, 0, 0, 100, 0)
assert proche(g[0], -d[0]) and proche(g[1], d[1]) and g[2] < 0 < d[2] and proche(g[2], -d[2])      # symétrique, la lecture va dans le sens horaire
assert proche(m[0], 0) and proche(m[1], -100)                                 # sommet du cercle
# côté « centre » à 180° : inscription du bas, lisible à l'endroit (lettres vers le centre, lecture de gauche à droite)
g, m, d = G.positions(TROIS, 0, 0, 100, 180, 0, "centre")
assert g[0] < m[0] < d[0] and proche(m[1], 100) and proche(m[2] % 360, 0), (g, m, d)
assert proche(G.positions(TROIS, 0, 0, 100, 180, 0, "n'importe quoi")[0][0], G.positions(TROIS, 0, 0, 100, 180, 0, "exterieur")[0][0])      # côté inconnu : extérieur
# espacement : écarte les blocs sans changer le milieu ; longueur totale
assert proche(G.longueur(TROIS, 0), 30) and proche(G.longueur(TROIS, 5), 40) and G.longueur([], 5) == 0
s0, s5 = G.positions(TROIS, 0, 0, 100, 0, 0), G.positions(TROIS, 0, 0, 100, 0, 5)
assert proche(s0[1][0], s5[1][0]) and s5[2][0] - s5[0][0] > s0[2][0] - s0[0][0]
assert G.positions([], 0, 0, 100, 0) == []
# centre hors de la carte : même arc, mêmes distances au centre
for x, y, _ in G.positions(TROIS, 5000, -8000, 9000, 33):
    assert proche(math.hypot(x - 5000, y + 8000), 9000, 1e-6)
# point de rotation : le milieu du texte reste en place quand le centre bouge
for o in (0, 90, 180, -135):
    ax, ay = 100 + 50 * math.sin(math.radians(o)), 100 - 50 * math.cos(math.radians(o))
    r, o2 = G.recentrer(100, 100, 50, o, 160, 40)
    assert proche(160 + r * math.sin(math.radians(o2)), ax, 1e-6) and proche(40 - r * math.cos(math.radians(o2)), ay, 1e-6), (o, r, o2)
assert G.recentrer(100, 100, 50, 0, 100, 50.2)[0] == 1.0
assert all(proche(a, b) for a, b in zip(G.milieu(10, 20, 5, 90), (15, 20))) and all(proche(a, b) for a, b in zip(G.milieu(10, 20, 5, 180), (10, 25)))                      # centre sur le point : pas de division par zéro
# place disponible, bornage, taille
assert proche(G.disponible(100, 90), 100 * math.pi / 2) and proche(G.disponible(100, 90, 10), 100 * math.pi / 2 - 20) and G.disponible(10, 1, 50) == 0
assert G.nombre("12", 0, 0, 5) == 5 and G.nombre(None, 7, 0, 5) == 7 and G.nombre(float("nan"), 7, 0, 5) == 7 and G.nombre(float("inf"), 7, 0, 5) == 7 \
    and G.nombre(True, 7, 0, 5) == 7 and G.nombre("abc", 7, 0, 5) == 7 and G.nombre(-3, 0, 0, 5) == 0
assert G.plus_grande_taille(lambda px: px * 10, 5, 100, 500) == (50, True)
assert G.plus_grande_taille(lambda px: px * 10, 5, 100, 5000) == (100, True)
assert G.plus_grande_taille(lambda px: px * 10, 20, 100, 100) == (20, False)             # ne tient pas : taille minimale + faux
assert G.plus_grande_taille(lambda px: px * 10, 50, 10, 10000) == (50, True)             # bornes inversées : le minimum l'emporte, pas d'erreur

# ---------------------------------------------------------------------------------------------------- rendu par le moteur (pack factice, carte 900 × 600)
from PySide6.QtWidgets import QApplication
app = QApplication([])
tmp = Path(tempfile.mkdtemp())
pk_dir = tmp / "PACKS" / "jeu_arc"
(pk_dir / "types").mkdir(parents=True); (pk_dir / "styles").mkdir()
shutil.copytree(ROOT / "DATA", tmp / "DATA")
json.dump({"id": "jeu_arc", "nom": "Jeu arc", "version": "0.1", "api": 1, "format": [900, 600], "defauts": {"police": "DejaVu Sans"}}, open(pk_dir / "pack.json", "w"))
json.dump({"id": "carte_arc", "nom": "Carte arc", "ordre": 1, "champ_titre": "haut.texte", "graphe": {
    "fond": {"noeud": "fond"},
    "haut": {"noeud": "texte_courbe", "nom": "Arc haut", "etat": "oui", "entrees": {"texte": "TITRE", "centre_x": 450, "centre_y": 1100, "rayon": 900, "ouverture": 30,
             "taille_max": 80, "taille_min": 12}, "ui": {"section": "Textes", "ordre": 1}},
    "bas": {"noeud": "texte_courbe", "nom": "Arc bas", "etat": "oui", "entrees": {"texte": {"lien": ["haut", "texte"]}, "centre_x": 450, "centre_y": -500, "rayon": 900,
            "orientation": 180, "cote": "centre", "ouverture": {"lien": ["haut", "ouverture"]}, "taille_max": {"lien": ["haut", "taille_max"]},
            "taille_min": {"lien": ["haut", "taille_min"]}, "police": {"lien": ["haut", "police"]}, "peinture": {"lien": ["haut", "peinture"]}},
            "ui": {"section": "Textes", "ordre": 2}}}}, open(pk_dir / "types" / "carte_arc.json", "w"))
json.dump({"id": "style_arc", "nom": "Arc", "groupe": "Cartes", "ordre": 1, "type": "carte_arc", "variante": True, "valeurs": {
    "fond.fond": {"type": "couleur", "couleur": "#ffffff"}, "haut.peinture": {"type": "couleur", "couleur": "#000000"}, "haut.police": "DejaVu Sans"}, "etats": {}},
    open(pk_dir / "styles" / "style_arc.json", "w"))
from yacm_engine import Pack
from yacm_engine.check import check_pack
from yacm_engine.graph import render_card
from yacm_engine.styles import new_card
pk = Pack(pk_dir)
assert not pk.errors and not check_pack(pk), (pk.errors, check_pack(pk))


def carte(**valeurs):
    c = new_card(pk, "style_arc")
    c["valeurs"].update({f"haut.{k}": v for k, v in valeurs.items()})
    return c


def rendre(c):
    im, rep = render_card(c, pk, with_report=True)
    assert (im.width(), im.height()) == (900, 600)
    assert not any("erreur (" in w for w in rep.warnings), rep.warnings                      # un nœud qui lève une exception est signalé par « erreur (…) »
    return im, rep


def encre(im, x0, y0, x1, y1):
    n = 0
    for y in range(max(0, y0), min(im.height(), y1)):
        for x in range(max(0, x0), min(im.width(), x1)):
            n += (im.pixelColor(x, y).red() < 128)
    return n


def octets(im):
    return im.constBits().tobytes()

im, rep = rendre(carte())
assert not rep.warnings, rep.warnings
assert rep.sizes["haut"] == 80 and rep.sizes["bas"] == 80, rep.sizes                         # texte court : taille maximale
assert encre(im, 0, 0, 900, 300) > 500 and encre(im, 0, 300, 900, 600) > 500, "les deux arcs sont dessinés (un en haut, un en bas)"
assert encre(im, 0, 0, 900, 40) == 0 and encre(im, 0, 560, 900, 600) == 0
hauts = [i for i in rep.items if i["key"] == "haut"][0]
assert abs(hauts["cx"] - 450) < 15 and hauts["cy"] < 200, hauts                              # centré sur l'orientation, au-dessus du centre de la carte… et du canvas
bas = [i for i in rep.items if i["key"] == "bas"][0]
assert abs(bas["cx"] - 450) < 15 and 330 < bas["cy"] < 400, bas              # ligne de base à y = 400, lettres vers le centre (vers le haut)

# le texte du bas suit le texte du haut (lien) ; les deux changent ensemble
im2, _ = rendre(carte(texte="UN AUTRE TITRE"))
assert octets(im2) != octets(im) and encre(im2, 0, 300, 900, 600) != encre(im, 0, 300, 900, 600)
# rayon plus petit = courbure plus forte : l'encre descend plus bas sur les côtés
plat, _ = rendre(carte(rayon=900, texte="TITRE LONG POUR VOIR")); serre, _ = rendre(carte(rayon=300, ouverture=120, texte="TITRE LONG POUR VOIR"))
assert octets(plat) != octets(serre)
# texte long : taille réduite, jamais sous le minimum ; trop long : minimum + avertissement, rien de planté
moyen, repm = rendre(carte(texte="UN TITRE ASSEZ LONG POUR RÉDUIRE LA TAILLE"))
assert 12 <= repm.sizes["haut"] < 80 and not repm.warnings, repm.sizes
long_, repl = rendre(carte(texte="ABCDEFGHIJ " * 40))
assert repl.sizes["haut"] == 12 and any("ne tient pas dans son arc" in w for w in repl.warnings), (repl.sizes, repl.warnings)
assert encre(long_, 0, 0, 900, 300) > 0                                                      # dessiné quand même (même politique que les textes natifs)
énorme, repe = rendre(carte(texte="A" * 1500))
assert any("trop long" in w for w in repe.warnings)
# valeurs invalides ou absentes : aucune exception, rendu possible
for valeur in (None, "abc", 0, -5, float("nan"), float("inf"), 1e12, [], {}, True):
    for cle in ("rayon", "ouverture", "centre_x", "centre_y", "espacement", "taille_max", "taille_min", "orientation", "cote", "police", "peinture", "contour"):
        rendre(carte(**{cle: valeur}))
vide, repv = rendre(carte(texte="")); assert not repv.warnings and encre(vide, 0, 0, 900, 300) == 0
blanc, repb = rendre(carte(texte="   ")); assert not repb.warnings
# style local : gras, italique, souligné par balises ; contour
gras, _ = rendre(carte(texte="<b>TITRE</b>")); ital, _ = rendre(carte(texte="<i>TITRE</i>")); soul, _ = rendre(carte(texte="<u>TITRE</u>"))
assert len({octets(im), octets(gras), octets(ital), octets(soul)}) == 4
contour, _ = rendre(carte(contour={"ep": 6, "peinture": {"type": "couleur", "couleur": "#ff0000"}}))
assert octets(contour) != octets(im)
# accents et lettres combinantes : une lettre = un groupe (jamais séparés de leur accent)
import importlib.util
spec = importlib.util.spec_from_file_location("rendu_courbe", ROOT / "yacm_engine" / "noeuds" / "texte_courbe" / "rendu.py"); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
assert mod.groupes("é") == ["é"] and mod.groupes("éa") == ["é", "a"] and mod.groupes("") == []
# état « non » : rien n'est dessiné
c = carte(); c["etats"] = {"haut": "non", "bas": "non"}
assert encre(render_card(c, pk), 0, 0, 900, 600) == 0
# pas de régression : un type sans texte courbé rend comme avant (fond seul)
# valeur de carte vide (None) : celle du type, puis celle du nœud avec ses jetons résolus (« $defauts.police » ne doit jamais servir de nom de police)
from types import SimpleNamespace as NS
faux = NS(v=lambda nom: None, inst={"entrees": {"rayon": 12}}, node=NS(entrees={"police": {"defaut": "$defauts.police"}, "rayon": {"defaut": 400}}),
          resoudre=lambda v: "Garamond" if v == "$defauts.police" else v)
assert mod.reglage(faux, "police") == "Garamond" and mod.reglage(faux, "rayon") == 12 and mod.reglage(faux, "inconnu") is None
print("OK test_texte_courbe")
