"""Changement de format d'un pack : les cartes faites pour l'ancien format sont étirées au nouveau à l'ouverture (jamais deux fois) ;
le pack Warhammer Quest (780×1230 : carte de 60×90 mm avec 4 mm de blanc uniforme, visuel 52×82 mm) ouvre ses anciens decks."""
import copy
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine import Pack, fichiers, impression as imp
from yacm_engine import changement_format as cf

# 1. quelle version de fichier relève de quel format
man = {"format": [780, 1230], "historique_format": [{"version": "0.3.40", "avant": [768, 1152]}]}
assert cf.ancien_format(man, "0.3.39") == (768, 1152) and cf.ancien_format(man, "0.3.9") == (768, 1152)
assert cf.ancien_format(man, "0.3.40") is None and cf.ancien_format(man, "0.4.0") is None and cf.ancien_format(man, "1.0") is None
assert cf.ancien_format(man, "") is None and cf.ancien_format(man, None) is None and cf.ancien_format({"format": [780, 1230]}, "0.1") is None
assert cf.ancien_format({"format": [780, 1230], "historique_format": [{"version": "9", "avant": "x"}, {"version": "?", "avant": [1, 1]}]}, "0.1") is None, "entrées invalides ignorées"
assert cf.ancien_format({"format": [768, 1152], "historique_format": [{"version": "9", "avant": [768, 1152]}]}, "1") is None, "même format : rien à faire"

# 2. étirement d'une carte : zones (4 ou 2 nombres), objets libres ; le reste est intact
sx, sy = 780 / 768, 1230 / 1152
carte = {"valeurs": {"titre.zone": [6, 30, 756, 108], "pastille.zone": [2, 917], "titre.texte": "A", "flux.zone": None, "x.zone": "oups", "haut.taille": 40},
         "objets": [{"kind": "image", "x": 384.0, "y": 576.0, "echelle": 1.0, "rot": 0}, {"kind": "texte", "x": 100, "y": 200, "l": 300, "h": 80, "taille": 24, "marge": 6}]}
cf.etirer_carte(carte, sx, sy)
v = carte["valeurs"]
assert v["titre.zone"] == [round(6 * sx), round(30 * sy), round(756 * sx), round(108 * sy)] and v["pastille.zone"] == [round(2 * sx), round(917 * sy)]
assert v["titre.texte"] == "A" and v["flux.zone"] is None and v["x.zone"] == "oups" and v["haut.taille"] == 40
assert (carte["objets"][0]["x"], carte["objets"][0]["y"]) == (390.0, 615.0) and carte["objets"][0]["echelle"] == round(sx, 4)
t = carte["objets"][1]
assert (t["x"], t["y"], t["l"], t["h"]) == (101.6, 213.5, round(300 * sx), round(80 * sy)) and t["taille"] == 24 and t["marge"] == 6, "la police ne change pas"

# 3. lecture d'un fichier : étiré s'il est d'une version antérieure du pack, laissé tel quel sinon
pk = Pack(ROOT / "PACKS" / "warhammer_quest")
assert list(pk.format) == [780, 1230] and pk.manifest["historique_format"] == [{"version": "0.3.40", "avant": [768, 1152]}] and not pk.errors, pk.errors
tmp = Path(tempfile.mkdtemp())
ancienne = {"format": 4, "pack": "warhammer_quest", "type": "evenement", "valeurs": {"titre.zone": [6, 30, 756, 108]}, "objets": [], "etats": {}}


class Faux:                                                  # un pack qui s'est appelé autrement, ou qui n'a pas changé de format
    id, manifest, format = "autre", {"format": [780, 1230], "historique_format": man["historique_format"]}, (780, 1230)


def ecrire(version, nom):
    f = tmp / nom
    class P:                                                 # pack « d'une autre époque » pour l'écriture (version estampillée dans le fichier)
        id, nom, manifest = "warhammer_quest", "Warhammer Quest (1995)", {"version": version}
    fichiers.write_card(f, copy.deepcopy(ancienne), P)
    return f

vieux, neuf = ecrire("0.3.39", "vieux.yacmcard"), ecrire("0.3.40", "neuf.yacmcard")
zone = cf.etirer_zone_texte([6, 30, 756, 108], sx, sy)      # « titre » : texte court (texte_ajuste)
assert fichiers.read(vieux, pk)["carte"]["valeurs"]["titre.zone"] == zone, "ancienne version : étirée"
assert fichiers.read(neuf, pk)["carte"]["valeurs"]["titre.zone"] == [6, 30, 756, 108], "version actuelle : intacte"
assert fichiers.read(vieux)["carte"]["valeurs"]["titre.zone"] == [6, 30, 756, 108], "sans pack : lecture brute"
assert fichiers.read(vieux, Faux)["carte"]["valeurs"]["titre.zone"] == [6, 30, 756, 108], "autre pack : intact"
# enregistrée avec le pack actuel, la carte porte la nouvelle version : relue, elle n'est plus étirée
lue = fichiers.read(vieux, pk)["carte"]
fichiers.write_card(vieux, lue, pk)
assert fichiers.read(vieux, pk)["carte"]["valeurs"]["titre.zone"] == zone, "jamais deux fois"
vieux_deck = ecrire("0.3.39", "d.yacmcard")
fichiers.write_deck(tmp / "d.yacmdeck", {"nom": "d", "ordre": ["a"]}, {"a": copy.deepcopy(ancienne)}, type("P", (), {"id": "warhammer_quest", "nom": "W", "manifest": {"version": "0.3.39"}})())
assert fichiers.read(tmp / "d.yacmdeck", pk)["cartes"]["a"]["valeurs"]["titre.zone"] == zone, "deck : chaque carte est étirée"

# 4. le deck de production d'essai (enregistré avec la version 0.3.32) : ses 8 cartes s'ouvrent et se dessinent au nouveau format
data = fichiers.read(ROOT / "exemples" / "installation" / "deck_reel_allege.yacmdeck", pk)
brut = json.loads(zipfile.ZipFile(ROOT / "exemples" / "installation" / "deck_reel_allege.yacmdeck").read("contenu.json"))
assert len(data["cartes"]) == 8
for nom, c in data["cartes"].items():
    for o, o0 in zip(c.get("objets", []), brut["cartes"][nom].get("objets", [])):
        assert abs(o["x"] - o0["x"] * sx) < 0.11 and abs(o["y"] - o0["y"] * sy) < 0.11, nom
    for cle, z in c["valeurs"].items():
        if cle.endswith(".zone") and isinstance(z, list):
            texte = cle.rsplit(".", 1)[0] in cf.instances_texte(pk, c.get("type"))
            assert z == (cf.etirer_zone_texte if texte else cf.etirer_zone)(brut["cartes"][nom]["valeurs"][cle], sx, sy), (nom, cle)

# 5. le format du pack : carte 60×90 mm, bord blanc de 4 mm uniforme, visuel de 52×82 mm sans déformation
prm = imp.parametres(pk)
assert prm["taille_mm"] == [60.0, 90.0] and prm["bord_blanc_mm"] == 4.0
p = imp.plan(tuple(pk.format), (60, 90), 5, 300, 4.0)
x, y, w, h = p["visuel"]
assert p["deformation"] == 0 and abs(w / h - 52 / 82) < 0.002 and abs((w / h) - pk.format[0] / pk.format[1]) < 0.002, (p["visuel"], p["deformation"])
assert all(abs(b - 4.0) < 0.1 for b in p["bords_mm"]), ("4 mm de blanc sur les quatre côtés (à un pixel d'impression près)", p["bords_mm"])
print("OK changement de format")
