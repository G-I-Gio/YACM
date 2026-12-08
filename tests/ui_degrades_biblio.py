"""Bibliothèque de dégradés, lot 1 : nom unique (remplacer / autre nom / verrouillé), conservation du groupe et des étiquettes, favoris, récents, étiquettes
personnelles sur les dégradés verrouillés, recherche, import avec choix des conflits, valeurs hostiles dans la configuration, fenêtre « nom déjà pris »."""
import json, os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from yacm_app import ui
from yacm_app.dialogs import nom_pris
from yacm_app.workspace import Workspace
from yacm_engine import recherche_palette as rech

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
S1 = {"stops": [{"pos": 0, "couleur": "#ff0000"}, {"pos": 1, "couleur": "#0000ff"}]}
S2 = {"stops": [{"pos": 0, "couleur": "#00ff00"}, {"pos": 1, "couleur": "#222222"}]}
verrouille = next(i for i, e in ws.degrades.items() if e.get("_origine") == "DATA")
nom_verrou = ws.degrades[verrouille]["nom"]

def fichier(did):
    return json.loads(Path(ws.degrades[did]["_chemin"]).read_text(encoding="utf-8"))

# 1. enregistrement : groupe et étiquettes écrits, puis conservés quand on remplace les repères
a = ws.save_degrade(S1, "Rouge bleu", meta={"groupe": "  Mes  essais ", "tags": ["Chaud", "chaud", "Nuit"]})
f = fichier(a)
assert f["groupe"] == "Mes essais" and f["tags"] == ["Chaud", "Nuit"] and f["ordre"] == 500, f
ws.degrades[a]["ordre"] = 123
Path(ws.degrades[a]["_chemin"]).write_text(json.dumps({**f, "ordre": 123, "nuancier": "x"}), encoding="utf-8")
ws.pack.reload()
assert ws.save_degrade(S2, "Rouge bleu", a) == a
f = fichier(a)
assert f["groupe"] == "Mes essais" and f["tags"] == ["Chaud", "Nuit"] and f["ordre"] == 123 and f["nuancier"] == "x" and f["stops"][0]["couleur"] == "#00ff00", f
ws.save_degrade(S2, "Rouge bleu", a, meta={"tags": [], "groupe": ""})
assert "tags" not in fichier(a) and "groupe" not in fichier(a), "liste vide : on retire"

# 2. nom unique
for nom in ("Rouge bleu", "  ROUGE   bleu "):
    try:
        ws.save_degrade(S1, nom)
        raise AssertionError("doublon accepté")
    except rech.NomPrisError as e:
        assert e.existant == a and not e.verrouille
assert len([e for e in ws.degrades.values() if e["_origine"] == "USERDATA"]) == 1
assert ws.save_degrade(S1, "rouge bleu", remplacer=True) == a and fichier(a)["stops"][0]["couleur"] == "#ff0000", "remplacement : même identifiant"
b = ws.save_degrade(S2, "Autre")
assert ws.save_degrade(S2, "Rouge bleu", b, remplacer=True) == a and b in ws.degrades, "on édite B, on prend le nom de A : A est remplacé, B reste"
for remp in (False, True):
    try:
        ws.save_degrade(S1, nom_verrou.upper(), remplacer=remp)
        raise AssertionError("nom du pack accepté")
    except rech.NomPrisError as e:
        assert e.verrouille and e.existant == verrouille
assert ws._sauver_degrade(S1, nom_verrou, None)                      # flux internes (migration, conflit) : pas de contrôle
ws.supprimer_degrade(next(i for i, e in ws.degrades.items() if e["_origine"] == "USERDATA" and e["nom"] == nom_verrou))
ws.renommer_degrade(b, "Autre 2")
try:
    ws.renommer_degrade(b, "Rouge bleu")
    raise AssertionError
except rech.NomPrisError:
    pass
ws.renommer_degrade(b, "Autre 2")                                               # son propre nom : permis
assert ws.degrades[b]["nom"] == "Autre 2"

# 3. duplication : noms libres et métadonnées
ws.save_degrade(S1, "Etiqueté", meta={"groupe": "G", "tags": ["t1"]})
e0 = next(i for i, e in ws.degrades.items() if e["nom"] == "Etiqueté")
c1, c2 = ws.dupliquer_entree("degrades", e0), ws.dupliquer_entree("degrades", e0)
assert ws.degrades[c1]["nom"] == "Etiqueté (copie)" and ws.degrades[c2]["nom"] == "Etiqueté (copie 2)"
assert ws.degrades[c1]["groupe"] == "G" and ws.degrades[c1]["tags"] == ["t1"]
cv = ws.dupliquer_entree("degrades", verrouille)
assert ws.degrades[cv]["nom"] == nom_verrou + " (copie)" and ws.degrades[cv]["_origine"] == "USERDATA"

# 4. import : renommer (défaut), ignorer, remplacer ; un nom du pack est toujours renommé
lus = [{"nom": "Rouge bleu", "stops": S2["stops"]}, {"nom": nom_verrou, "stops": S2["stops"]}, {"nom": "Neuf", "stops": S1["stops"]}]
r = ws.importer_degrades(lus, "ignorer")
assert r == {"ajoutes": 2, "ignores": 1, "remplaces": 0}, r
assert any(e["nom"] == nom_verrou + " (importé 2)" or e["nom"].startswith(nom_verrou + " (importé") for e in ws.degrades.values())
S3 = [{"pos": 0, "couleur": "#123456"}, {"pos": 1, "couleur": "#654321"}]
r = ws.importer_degrades([{"nom": "Rouge bleu", "stops": S3}], "remplacer")
assert r["remplaces"] == 1 and r["ajoutes"] == 0 and fichier(a)["stops"][0]["couleur"] == "#123456", r
r = ws.importer_degrades([{"nom": "Rouge bleu", "stops": S1["stops"]}])
assert r["ajoutes"] == 1 and any(e["nom"] == "Rouge bleu (importé)" for e in ws.degrades.values())

# 5. favoris, récents
assert ws.favoris_degrades() == [] and ws.basculer_favori_degrade(a) is True and ws.basculer_favori_degrade(verrouille) is True
assert ws.favoris_degrades() == [verrouille, a] and ws.basculer_favori_degrade("inconnu") is False
assert ws.basculer_favori_degrade(a) is False and ws.favoris_degrades() == [verrouille]
for n in range(40):                                                             # plus de 30 usages : les récents sont bornés
    ws.save_degrade({"stops": S1["stops"]}, f"Récent {n}")
    ws.noter_degrade(next(i for i, e in ws.degrades.items() if e["nom"] == f"Récent {n}"))
ws.noter_degrade("inconnu")
assert len(ws.recents_degrades()) == 30 and ws.degrades[ws.recents_degrades()[0]]["nom"] == "Récent 39"
cfg = json.loads((tmp / "config.json").read_text(encoding="utf-8"))
assert "palette_degrades" in cfg and set(cfg["palette_degrades"]) == {"favoris", "recents", "etiquettes"}

# 6. étiquettes : les miens dans le fichier, les verrouillés dans la configuration
assert ws.definir_etiquettes_degrade(a, ["Soleil", "soleil", "Doré"]) == ["Soleil", "Doré"] and fichier(a)["tags"] == ["Soleil", "Doré"]
assert ws.definir_etiquettes_degrade(verrouille, ["Mon étiquette"]) == ["Mon étiquette"]
assert "Mon étiquette" not in Path(ws.degrades[verrouille]["_chemin"]).read_text(encoding="utf-8"), "le fichier du pack n'est jamais modifié"
assert "Mon étiquette" in ws.etiquettes_degrade(verrouille) and "Soleil" in ws.etiquettes_degrade(a) and ws.etiquettes_degrade("inconnu") == []
assert verrouille in ws.chercher_degrades("mon etiquette") and a in ws.chercher_degrades("SOLEIL") and a not in ws.chercher_degrades("mon etiquette")
assert ws.chercher_degrades("")[0] == verrouille, "favori en tête"
assert dict(ws.etiquettes_connues_degrades()).get("Soleil") == 1
ws.definir_etiquettes_degrade(verrouille, [])
assert "Mon étiquette" not in ws.etiquettes_degrade(verrouille)
# supprimer : annotations oubliées
ws.definir_etiquettes_degrade(c1, ["tmp"]); ws.basculer_favori_degrade(c1)
ws.supprimer_degrade(c1)
assert c1 not in ws.favoris_degrades() and c1 not in json.loads((tmp / "config.json").read_text(encoding="utf-8"))["palette_degrades"]["favoris"]

# 7. configuration hostile : jamais d'exception
for hostile in (None, 5, "x", [], {"favoris": 5, "recents": {"a": 1}, "etiquettes": [1]}, {"favoris": [None, 3, "a/../b", "x" * 9999], "etiquettes": {"a": {"b": 1}, "": ["z"]}},
                {"favoris": ["fantome"] * 10000, "etiquettes": {f"i{n}": ["t"] for n in range(5000)}}):
    ws.set_config("palette_degrades", hostile)
    assert isinstance(ws.favoris_degrades(), list) and isinstance(ws.recents_degrades(), list) and isinstance(ws.chercher_degrades("a"), list)
    ws.etiquettes_connues_degrades(); ws.noter_degrade(a); ws.basculer_favori_degrade(a)
# fichiers de dégradés hostiles dans « mes dégradés »
d = Path(ws.pack.user) / "degrades"
d.mkdir(parents=True, exist_ok=True)
(d / "h1.json").write_text(json.dumps({"id": "h1", "nom": "Hostile", "stops": S1["stops"], "groupe": {"x": 1}, "tags": {"a": 1}}), encoding="utf-8")
(d / "h2.json").write_text(json.dumps({"id": "h2", "nom": ["liste"], "stops": S1["stops"], "tags": [None, 3, "ok"] * 100}), encoding="utf-8")
ws.pack.reload()
assert "h1" in ws.degrades and "groupe" not in ws.degrades["h1"] and "tags" not in ws.degrades["h1"] and ws.degrades["h2"]["tags"] == ["ok"]
assert len(ws.degrades.get("h2", {}).get("tags", [])) <= rech.MAX_ETIQUETTES
ws.chercher_degrades("hostile"); ws.etiquettes_connues_degrades()

# 8. fenêtre « nom déjà pris » (réponse simulée)
reponse = {"i": 0}
QMessageBox.exec = lambda self: 0
QMessageBox.clickedButton = lambda self: self.buttons()[reponse["i"]]
appels = []
def sauver(nom, remp):
    appels.append((nom, remp))
    return ws.save_degrade(S1, nom, None, remp)
reponse["i"] = 0                                                                # « Remplacer »
fait, did = nom_pris.enregistrer(None, ws, "Rouge bleu", sauver)
assert fait and did == a and appels[-1] == ("Rouge bleu", True) and len(appels) == 2, appels
reponse["i"] = 1                                                                # « Choisir un autre nom »
fait, did = nom_pris.enregistrer(None, ws, "Rouge bleu", sauver)
assert not fait and did is None
appels.clear(); reponse["i"] = 0                                                # nom du pack : « Enregistrer sous (perso) »
fait, did = nom_pris.enregistrer(None, ws, nom_verrou, sauver)
assert fait and ws.degrades[did]["nom"] == nom_verrou + " (perso)", ws.degrades[did]["nom"]
reponse["i"] = 1
fait, did = nom_pris.enregistrer(None, ws, nom_verrou, sauver)
assert not fait
fait, did = nom_pris.enregistrer(None, ws, "Tout neuf", sauver)
assert fait and ws.degrades[did]["nom"] == "Tout neuf"
print("OK ui_degrades_biblio")
