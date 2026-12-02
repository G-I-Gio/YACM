"""Appliquer des réglages à d'autres cartes d'après les champs identiques : types différents, objets, protections, série, annulation."""
import copy, os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import appliquer as A, ordre

ws = Workspace(user=Path(tempfile.mkdtemp()))
ws.create_project("Deck"); ws.open_project("deck")
pk = ws.pack

def add(style, name, title=None):
    c = ws.new_card(style)
    if title:
        c["valeurs"]["titre.texte"] = title
    ws.save_card(c, ws.project / name)
    return ws.project / name

f1 = add("tresor_classique", "a.yacmcard", "Un")
f2 = add("tresor_classique", "b.yacmcard", "Deux")
f3 = add("tresor_classique", "c.yacmcard", "Trois")
f4 = add("equipement_base", "e.yacmcard", "Quatre")                                   # autre type, mêmes champs de titre
assert ws.load_card(f4)["type"] != ws.load_card(f1)["type"]

# la carte source est modifiée : dégradé du titre, un texte, un élément, un objet
src = ws.load_card(f1); base = copy.deepcopy(src)
grad = {"type": "degrade", "id": "or_riche"} if False else {"type": "couleur", "couleur": "#12ab34"}
src["valeurs"]["titre.peinture"] = grad
src["valeurs"]["titre.texte"] = "TITRE SOURCE"
o = ws.make_text_object(src); o["id"] = "o1"; o["markup"] = "LOGO"; src["objets"] = [o]
cands = ws.apply_candidates(src, base)
mod = {c["key"] for c in cands if c["modifie"]}
assert "valeurs:titre.peinture" in mod and "valeurs:titre.texte" in mod and "objet:o1" in mod and "ordre" not in mod
assert not any(c["key"] == "valeurs:titre.peinture" and c["groupe"] != "apparence" for c in cands)
assert next(c for c in cands if c["key"] == "valeurs:titre.texte")["groupe"] == "textes"
assert any(c["groupe"] == "etats" for c in cands) and any(c["key"] == "valeurs:titre.peinture" for c in cands)

# aperçu : champs identiques, y compris sur un autre type ; aucune écriture
keys = ["valeurs:titre.peinture"]
plan = ws.apply_plan(src, keys, [f2, f3, f4])
assert all(pl["cles"] == keys for pl in plan.values()), plan
assert ws.load_card(f2)["valeurs"]["titre.peinture"] != grad
# un champ absent du type cible est ignoré
assert not A.applicable(pk, ws.new_card("dos_valeur_catacombes"), ws.load_card(f4), "valeurs:valeur.texte")

# application : seule l'apparence cochée part; textes et objets jamais sans être cochés
r = ws.apply_to_cards(src, f1, keys, [f2, f3, f4], "Dégradé du titre")
assert sorted(r["modifiees"]) == ["b.yacmcard", "c.yacmcard", "e.yacmcard"] and r["operation"]
for f in (f2, f3, f4):
    c = ws.load_card(f)
    assert c["valeurs"]["titre.peinture"] == grad and c["valeurs"]["titre.texte"] in ("Deux", "Trois", "Quatre") and not c["objets"]
assert ws.load_card(f1)["valeurs"]["titre.texte"] == "TITRE SOURCE"                  # la carte source a été enregistrée
op = ws.journal.history_ops()[0]
assert op["kind"] == "appliquer" and len(op["cartes"]) == 4
# idempotent : rien à changer la seconde fois
r2 = ws.apply_to_cards(ws.load_card(f1), f1, keys, [f2, f3, f4], "x")
assert r2["modifiees"] == [] and r2["operation"] is None

# annulation depuis le journal
rep = ws.undo_op(op["id"])
assert ws.load_card(f2)["valeurs"]["titre.peinture"] != grad and ws.load_card(f1)["valeurs"]["titre.texte"] == "Un"

# objets : copiés sur demande, liés, mis à jour (pas dupliqués), remplacement explicite
src = ws.load_card(f1); src["valeurs"]["titre.texte"] = "Un"
o = ws.make_text_object(src); o["id"] = "o1"; o["markup"] = "LOGO"; o["x"], o["y"] = 111, 222; src["objets"] = [o]
ws.apply_to_cards(src, f1, ["objet:o1"], [f2, f3], "Logo")
assert ws.load_card(f1)["objets"][0].get("lien")
c2 = ws.load_card(f2)
assert len(c2["objets"]) == 1 and c2["objets"][0]["markup"] == "LOGO" and (c2["objets"][0]["x"], c2["objets"][0]["y"]) == (111, 222)
src = ws.load_card(f1); src["objets"][0]["markup"] = "LOGO 2"
ws.apply_to_cards(src, f1, ["objet:o1"], [f2, f3], "Logo")
c2 = ws.load_card(f2); assert len(c2["objets"]) == 1 and c2["objets"][0]["markup"] == "LOGO 2"
manuel = ws.make_text_object(c2); manuel["id"] = "o9"; c2["objets"].append(manuel); ws.save_card(c2, f2)
ws.apply_to_cards(src, f1, ["objet:o1"], [f2], "Logo")
assert len(ws.load_card(f2)["objets"]) == 2                                              # sans remplacement : l'objet de la carte cible reste
ws.apply_to_cards(src, f1, ["objet:o1"], [f2], "Logo", replace_objects=True)
assert [x["markup"] for x in ws.load_card(f2)["objets"]] == ["LOGO 2"]

# ordre et verrous : même type seulement
src = ws.load_card(f1)
ordre.move(pk, src, pk.types[src["type"]], "titre", -1, ordre.default_sequence(pk, src, pk.types[src["type"]]))
src["verrous"]["titre"] = False
ws.apply_to_cards(src, f1, ["ordre", "verrous"], [f3, f4], "Calques")
c3, c4 = ws.load_card(f3), ws.load_card(f4)
assert c3.get("ordre") == src["ordre"] and c3["verrous"]["titre"] is False
assert not c4.get("ordre")                                                               # autre type : l'ordre n'est pas applicable
assert c4["verrous"]["titre"] is False                                                   # mais le verrou d'un calque commun l'est

# série : un réglage propre à une carte est protégé; « écraser » force; une application hors série crée un écart
m = ws.new_card("dos_valeur_catacombes")
lg = ws.serie_lignes_defaut("dos_valeur"); lg[0]["valeurs"]["valeur"] = "D11-D13"
ws.generate_series(m, lg, "S")
sf = {f.stem: f for f in ws.card_files() if f.stem.startswith("d1")}
s1 = ws.load_card(sf["d11"]); s1["valeurs"]["niveau.texte"] = "NIVEAU 4"
r = ws.apply_to_cards(s1, sf["d11"], ["valeurs:niveau.texte"], [sf["d12"], sf["d13"]], "Niveau")
assert ws.load_card(sf["d12"])["valeurs"]["niveau.texte"] == "NIVEAU 4"
assert "valeurs:niveau.texte" in ws.load_card(sf["d12"])["serie"]["ecarts"]                # carte de série hors portée « série » : écart
s1 = ws.load_card(sf["d11"]); s1["valeurs"]["niveau.texte"] = "NIVEAU 5"
r = ws.apply_to_cards(s1, sf["d11"], ["valeurs:niveau.texte"], [sf["d12"], sf["d13"]], "Niveau", as_series=True)
assert sorted(n for n, _ in r["protegees"]) == ["d12.yacmcard", "d13.yacmcard"]               # leurs réglages propres les protègent
assert ws.load_card(sf["d12"])["valeurs"]["niveau.texte"] == "NIVEAU 4"
# protection : d12 a un écart « niveau », donc protégée tant qu'on n'écrase pas
pl = ws.apply_plan(s1, ["valeurs:niveau.texte"], [sf["d12"], sf["d13"]], overwrite_ecarts=False)
assert pl[sf["d12"]]["protegees"] == ["valeurs:niveau.texte"] and pl[sf["d12"]]["cles"] == []
r = ws.apply_to_cards(s1, sf["d11"], ["valeurs:niveau.texte"], [sf["d12"], sf["d13"]], "Niveau", overwrite_ecarts=True, as_series=True)
assert ws.load_card(sf["d12"])["valeurs"]["niveau.texte"] == "NIVEAU 5"
assert "valeurs:niveau.texte" not in ws.load_card(sf["d12"])["serie"]["ecarts"]
assert ws.deck()["series"][next(iter(ws.deck()["series"]))]["modele"]["valeurs"]["niveau.texte"] == "NIVEAU 5"
print("OK")
