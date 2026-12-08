"""Recherche, étiquettes, noms libres et annotations personnelles des palettes (moteur, sans Qt) : tolérance aux valeurs hostiles, accents/casse, ordre, bornes."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yacm_engine import annotations_palette as ann
from yacm_engine import recherche_palette as r
from yacm_engine.entrees_palette import degrades_valides

# normalisation et étiquettes
assert r.normaliser("  Épée   D'Or ") == "epee d'or" and r.normaliser(None) == "" and r.normaliser(3) == ""
assert r.etiquettes_valides(["Or", "or", " ÉCLAT ", "éclat", "", 5, None, "x" * 100]) == ["Or", "ÉCLAT", "x" * r.MAX_LONGUEUR]
assert r.etiquettes_valides("seul") == ["seul"] and r.etiquettes_valides({"a": 1}) == [] and r.etiquettes_valides(None) == []
assert len(r.etiquettes_valides([f"t{i}" for i in range(500)])) == r.MAX_ETIQUETTES
assert r.groupe_valide("  Métaux   chauds ") == "Métaux chauds" and r.groupe_valide(["x"]) == "" and len(r.groupe_valide("g" * 999)) == r.MAX_GROUPE

# nettoyage d'une entrée (et signalement)
vus = []
e = {"groupe": 12, "tags": "x", "nom": "N"}
r.nettoyer_entree(e, vus.append)
assert "groupe" not in e and e["tags"] == ["x"] and vus == ["groupe", "tags"], (e, vus)
e = {"groupe": "Bien", "tags": ["a", "b"]}
vus = []
r.nettoyer_entree(e, vus.append)
assert e == {"groupe": "Bien", "tags": ["a", "b"]} and not vus

# recherche
E = {"a": {"nom": "Or antique", "groupe": "Métaux", "tags": ["chaud", "royal"], "ordre": 2, "_origine": "DATA"},
     "b": {"nom": "Argent", "groupe": "Métaux", "ordre": 1, "_origine": "DATA"},
     "c": {"nom": "Feu d'ORage", "tags": ["or"], "ordre": 3, "_origine": "USERDATA"},
     "d": "pas un dict", "e": {"nom": 5, "tags": 7, "groupe": [1]}}
assert r.chercher(E, "") == ["b", "a", "c", "e"] or r.chercher(E, "")[:3] == ["b", "a", "c"], r.chercher(E, "")
assert r.chercher(E, "or") == ["a", "c"] and r.chercher(E, "METAUX") == ["b", "a"] and r.chercher(E, "métaux chaud") == ["a"]
assert r.chercher(E, "zzz") == [] and r.chercher(E, "or", favoris=["c"]) == ["c", "a"]
assert r.chercher(E, "royal", perso={"b": ["royal"]}) == ["b", "a"], "étiquette personnelle sur une entrée verrouillée"
assert r.chercher(E, "zzz", perso="hostile", favoris=[1, None]) == [] and r.chercher({}, "a") == []
assert r.regrouper(["b", "a", "c"], E, "Sans groupe") == [("Métaux", ["b", "a"]), ("Sans groupe", ["c"])]
assert r.etiquettes_connues(E, {"b": ["chaud", "Neuf"]})[0] == ("chaud", 2)
assert r.etiquettes_de(E["a"], ["CHAUD", "nouveau"]) == ["chaud", "royal", "nouveau"]

# noms pris et libres
assert r.nom_pris(E, "or ANTIQUE") == (None, "a") and r.nom_pris(E, "feu d'orage") == ("c", None) and r.nom_pris(E, "feu d'orage", sauf="c") == (None, None)
assert r.nom_pris(E, "   ") == (None, None) and r.nom_pris(E, "Inconnu") == (None, None)
E2 = {"x": {"nom": "A"}, "y": {"nom": "A (copie)"}, "z": {"nom": "B {n} {k}"}}
assert r.nom_libre(E2, "Z", "{n} (copie)", "{n} (copie {k})") == "Z"
assert r.nom_libre(E2, "A", "{n} (copie)", "{n} (copie {k})") == "A (copie 2)"
assert r.nom_libre(E2, "B {n} {k}", "{n} (copie)", "{n} (copie {k})") == "B {n} {k} (copie)", "accolades dans le nom : aucun plantage"
try:
    raise r.NomPrisError("N", "id", True)
except ValueError as ex:
    assert ex.nom == "N" and ex.existant == "id" and ex.verrouille

# annotations personnelles
a = ann.lire({"favoris": ["a", "a", 3, "b/../x", "ok"], "recents": "x", "etiquettes": {"a": ["t", "T"], "": ["z"], "b": "nope", 4: ["q"]}})
assert a == {"favoris": ["a", "ok"], "recents": [], "etiquettes": {"a": ["t"], "b": ["nope"]}}, a
assert ann.lire(None) == {"favoris": [], "recents": [], "etiquettes": {}} and ann.lire([1])["favoris"] == []
assert ann.lire({"favoris": ["a", "b"]}, existants=["b"])["favoris"] == ["b"]
a = ann.lire({})
assert ann.basculer_favori(a, "a") is True and ann.basculer_favori(a, "b") is True and a["favoris"] == ["b", "a"] and ann.basculer_favori(a, "b") is False
for i in range(60):
    ann.noter_recent(a, f"r{i}")
ann.noter_recent(a, "r10")
assert len(a["recents"]) == ann.MAX_RECENTS and a["recents"][0] == "r10" and a["recents"].count("r10") == 1
ann.definir_etiquettes(a, "a", ["x", "X", "y"])
assert a["etiquettes"]["a"] == ["x", "y"]
ann.definir_etiquettes(a, "a", [])
assert "a" not in a["etiquettes"]
ann.definir_etiquettes(a, "a", ["k"]); ann.oublier(a, "a")
assert "a" not in a["favoris"] and "a" not in a["etiquettes"]

# contrôle du pack : groupe / tags invalides signalés, entrée gardée
S = [{"pos": 0, "couleur": "#fff"}, {"pos": 1, "couleur": "#000"}]
er = []
ok = degrades_valides({"g": {"stops": S, "groupe": {"x": 1}, "tags": [1, "a", "A"]}, "h": {"stops": S, "groupe": "Ok", "tags": ["a"]}}, er)
assert set(ok) == {"g", "h"} and "groupe" not in ok["g"] and ok["g"]["tags"] == ["a"] and len(er) == 2 and "g.json" in er[0] or "g" in er[0], er
print("OK recherche_palette")
