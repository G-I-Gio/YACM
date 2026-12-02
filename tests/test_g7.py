"""Lot G7 (généricité) : sortie `texte` de texte_ajuste, sortie `valeur` de image_choix (liables), lien prioritaire sur une valeur de carte,
`{style}` / `{style_id}` dans les noms de séries. Sur le pack de preuve (cartes à jouer : rang répété en bas, couleur du rang selon la couleur choisie)."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_engine import Pack, render_card
from yacm_engine.check import check_pack
from yacm_engine.series import avec_style, card_name, file_stem
from yacm_engine.styles import new_card
from yacm_app.workspace import Workspace

SRC = ROOT / "exemples" / "cartes_classiques"
pk = Pack(SRC)
assert not pk.errors and not check_pack(pk)
assert pk.nodes["texte_ajuste"].spec["sorties"]["texte"] == "TEXTE" and "valeur" in pk.nodes["image_choix"].spec["sorties"]

def carte(rang, couleur):
    c = new_card(pk, "classique"); c["valeurs"]["rang.texte"] = rang; c["valeurs"]["couleur.choix"] = couleur
    return c
def zone(img, x0, y0, x1, y1):
    return img.copy(x0, y0, x1 - x0, y1 - y0)
def encre(img, x0, y0, x1, y1):
    """Couleur moyenne des pixels sombres ou colorés d'une zone."""
    z = zone(img, x0, y0, x1, y1); n = r = g = b = 0
    for y in range(z.height()):
        for x in range(z.width()):
            p = z.pixelColor(x, y)
            if p.red() + p.green() + p.blue() < 600:
                n += 1; r += p.red(); g += p.green(); b += p.blue()
    return (r // n, g // n, b // n) if n else None

# 1. la couleur choisie pilote le symbole central, le symbole de coin et la teinte des deux rangs
rouge, noir = render_card(carte("7", "coeur"), pk), render_card(carte("7", "pique"), pk)
for img, attendu_rouge in ((rouge, True), (noir, False)):
    for z in ((20, 20, 130, 130), (620, 920, 740, 1030), (260, 380, 490, 650)):          # rang haut, rang bas, symbole central
        c = encre(img, *z); assert c is not None and (c[0] > 150 and c[1] < 60) == attendu_rouge, (z, c)

# 2. le rang du bas reprend celui du haut (sortie texte), et un lien l'emporte sur une valeur de carte
a = render_card(carte("Q", "pique"), pk)
b = carte("Q", "pique"); b["valeurs"]["rang_bas.texte"] = "ZZZ"
def octets(img):
    return bytes(img.constBits())            # l'image doit rester référencée tant que ses octets sont lus
ib = render_card(b, pk); assert octets(ib) == octets(a)
assert encre(zone(a, 600, 900, 750, 1050), 0, 0, 150, 150) is not None
c2 = carte("K", "pique")
ic2 = render_card(c2, pk); assert octets(ic2) != octets(a)                    # le texte lié change avec le rang

# 3. un nœud caché fournit tout de même ses sorties
c3 = carte("Q", "pique"); c3["etats"] = {"rang": "non"}
im3 = render_card(c3, pk)
assert encre(im3, 20, 20, 130, 130) is None and encre(im3, 620, 920, 740, 1030) is not None      # rang du haut caché, rang du bas toujours dessiné

# 4. le contrôleur signale un lien vers une sortie qui n'existe pas
tmp = Path(tempfile.mkdtemp()); d = tmp / "p"; shutil.copytree(SRC, d)
t = json.load(open(d / "types" / "carte_jeu.json")); t["graphe"]["rang_bas"]["entrees"]["texte"] = {"lien": ["rang", "inconnue"]}
json.dump(t, open(d / "types" / "carte_jeu.json", "w"))
assert any("n'a pas de sortie 'inconnue'" in e for e in check_pack(Pack(d)))

# 5. {style} et {style_id} dans les modèles de noms
vs = {"rang": "A", "couleur": "pique"}
assert card_name("{rang} {style}", avec_style(vs, {"id": "classique", "nom": "Classique"})) == "A Classique"
assert file_stem("{style_id}_{rang}{suffixe}", avec_style(vs, {"id": "classique", "nom": "Classique"}), "_x") == "classique_A_x"
assert avec_style({"style": "mien"}, {"id": "s", "nom": "S"})["style"] == "mien" and avec_style(vs, None) == vs
root = tmp / "app"; shutil.copytree(ROOT / "DATA", root / "DATA"); shutil.copytree(d, root / "PACKS" / "cartes_classiques")
pj = root / "PACKS" / "cartes_classiques" / "types" / "carte_jeu.json"
t = json.load(open(pj)); t["graphe"]["rang_bas"]["entrees"]["texte"] = {"lien": ["rang", "texte"]}
t["serie"]["fichier"] = "{style_id}_{rang}_{couleur}"; t["serie"]["nom_carte"] = "{rang} {couleur} ({style})"; json.dump(t, open(pj, "w"))
ws = Workspace(root=root, user=tmp / "u"); ws.create_project("J"); ws.open_project("j")
m = ws.new_card("classique"); lg = ws.serie_lignes_defaut("carte_jeu"); lg[0]["valeurs"] = {"rang": "A;K", "couleur": "pique"}
plan = ws.plan_series("carte_jeu", None, lg, m)
assert [(x["nom"], x["fichier"]) for x in plan["cartes"]] == [("A pique (Classique)", "classique_A_pique"), ("K pique (Classique)", "classique_K_pique")], plan["cartes"]
assert [x["fichier"] for x in ws.plan_series("carte_jeu", None, lg)["cartes"]] == ["_A_pique", "_K_pique"]      # sans carte modèle : variable vide, comme une variable absente
print("G7 OK")
