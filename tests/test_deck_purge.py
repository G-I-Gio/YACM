"""Une carte supprimée ne reste référencée nulle part : ni dans deck.json (ordre, quantités d'impression), ni dans le contenu.json d'un .yacmdeck exporté ;
un deck déjà pollué par une ancienne version est nettoyé à l'ouverture ; l'annulation de la suppression remet la carte."""
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import dos_impression as di
from yacm_app.workspace import Workspace
from yacm_engine import deck_valide

# pur : la fonction ne touche qu'à l'ordre et aux quantités
d = {"nom": "X", "ordre": ["a", "b", "b", "c"], "impression": {"quantites": {"a": 2, "b": 3}, "reglages": {"k": 1}}, "grille": {"lignes": 2}}
p = deck_valide.purger_cartes(d, ["a", "c"])
assert p["ordre"] == ["a", "c"] and p["impression"] == {"quantites": {"a": 2}, "reglages": {"k": 1}} and p["grille"] == d["grille"] and d["ordre"][1] == "b"
p = deck_valide.purger_cartes({"ordre": ["b"], "impression": {"quantites": {"b": 2}}}, [])
assert p == {"ordre": [], }, p

# entrées qui ne sont pas des noms (deck.json abîmé) : ignorées sans erreur
assert deck_valide.purger_cartes({"ordre": [1, ["x"], {"a": 1}, None, "a"]}, ["a"])["ordre"] == ["a"]
assert deck_valide.purger_cartes({"ordre": "abc", "impression": {"quantites": [1]}}, ["a"])["ordre"] == "abc"

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
slug = ws.create_project("D").name
ws.open_project(slug)
fich = {}
for t in ("a", "b", "c"):
    c = ws.new_card("tresor_classique")
    ws.set_card_title(c, t)
    fich[t] = ws.project / f"{t}.yacmcard"
    ws.save_card(c, fich[t])
deck = ws.deck()
di.fixer_quantite(deck, "b.yacmcard", 4)
di.fixer_quantite(deck, "c.yacmcard", 2)
ws.save_deck(deck)

# suppression : plus rien dans deck.json
ws.delete_card(fich["b"])
brut = json.loads((ws.project / "deck.json").read_text(encoding="utf-8"))
assert brut["ordre"] == ["a.yacmcard", "c.yacmcard"], brut["ordre"]
assert brut["impression"]["quantites"] == {"c.yacmcard": 2}, brut["impression"]

# une carte neuve de même nom ne reprend ni la place ni la quantité de l'ancienne
c = ws.new_card("tresor_classique")
ws.set_card_title(c, "b")
ws.save_card(c, fich["b"])
assert ws.deck()["ordre"] == ["a.yacmcard", "c.yacmcard", "b.yacmcard"], ws.deck()["ordre"]
assert di.quantite(ws.deck(), "b.yacmcard") == 1

# l'export ne cite que les cartes qu'il contient
ws.delete_card(fich["a"])
f = tmp / "d.yacmdeck"
ws.export_deck_file(f, "aucun")
contenu = json.loads(zipfile.ZipFile(f).read("contenu.json"))
assert contenu["deck"]["ordre"] == ["c.yacmcard", "b.yacmcard"] and set(contenu["cartes"]) == {"c.yacmcard", "b.yacmcard"}, contenu["deck"]["ordre"]
assert set(contenu["deck"].get("impression", {}).get("quantites", {})) <= set(contenu["cartes"])

# même avec un deck.json pollué à la main : l'export est propre, et l'ouverture nettoie le fichier
brut = json.loads((ws.project / "deck.json").read_text(encoding="utf-8"))
brut["ordre"] = ["fantome.yacmcard", *brut["ordre"]]
brut.setdefault("impression", {}).setdefault("quantites", {})["fantome.yacmcard"] = 7
(ws.project / "deck.json").write_text(json.dumps(brut), encoding="utf-8")
ws.export_deck_file(f, "aucun")
contenu = json.loads(zipfile.ZipFile(f).read("contenu.json"))
assert "fantome.yacmcard" not in json.dumps(contenu["deck"]), contenu["deck"]
ws.close_project()
ws.open_project(slug)
brut = json.loads((ws.project / "deck.json").read_text(encoding="utf-8"))
assert "fantome.yacmcard" not in json.dumps(brut), brut

# un .yacmdeck déjà pollué (ancienne version) s'ouvre propre
zin = zipfile.ZipFile(f)
pollue = tmp / "pollue.yacmdeck"
with zipfile.ZipFile(pollue, "w") as zo:
    for it in zin.infolist():
        raw = zin.read(it)
        if it.filename == "contenu.json":
            dd = json.loads(raw.decode("utf-8"))
            dd["deck"]["ordre"].insert(0, "fantome.yacmcard")
            raw = json.dumps(dd).encode("utf-8")
        zo.writestr(it, raw)
ws.start_deck_session(pollue)
assert ws.deck()["ordre"] == ["c.yacmcard", "b.yacmcard"], ws.deck()["ordre"]
ws.end_session()

# annulation de la suppression : la carte revient dans le deck
ws.open_project(slug)
ws.delete_card(ws.project / "c.yacmcard")
op = ws.journal.history_ops()[0]
ws.undo_op(op["id"])
assert (ws.project / "c.yacmcard").exists() and "c.yacmcard" in ws.deck()["ordre"], ws.deck()["ordre"]

# annulation : la carte retrouve son RANG et sa QUANTITÉ, les autres cartes ne bougent pas
ws.open_project(ws.create_project("Rang").name)
for t in ("a", "b", "c", "d"):
    c = ws.new_card("tresor_classique")
    ws.set_card_title(c, t)
    ws.save_card(c, ws.project / f"{t}.yacmcard")
deck = ws.deck()
deck["ordre"] = ["c.yacmcard", "b.yacmcard", "a.yacmcard", "d.yacmcard"]          # ordre personnalisé
di.fixer_quantite(deck, "b.yacmcard", 4)
di.fixer_quantite(deck, "d.yacmcard", 2)
ws.save_deck(deck)
ws.delete_card(ws.project / "b.yacmcard")
assert ws.deck()["ordre"] == ["c.yacmcard", "a.yacmcard", "d.yacmcard"] and di.quantite(ws.deck(), "b.yacmcard") == 1
ws.undo_op(ws.journal.history_ops()[0]["id"])
assert ws.deck()["ordre"] == ["c.yacmcard", "b.yacmcard", "a.yacmcard", "d.yacmcard"], ws.deck()["ordre"]
assert di.quantite(ws.deck(), "b.yacmcard") == 4 and di.quantite(ws.deck(), "d.yacmcard") == 2 and di.quantite(ws.deck(), "a.yacmcard") == 1

# ... même si le deck a bougé entre-temps (une autre carte déplacée, une quantité changée) : seuls rang et quantité de la carte revenue sont remis
ws.delete_card(ws.project / "b.yacmcard")
deck = ws.deck()
deck["ordre"] = ["d.yacmcard", "c.yacmcard", "a.yacmcard"]
di.fixer_quantite(deck, "a.yacmcard", 3)
ws.save_deck(deck)
ws.undo_op(next(o for o in ws.journal.history_ops() if o["label"] == "Suppression d'une carte")["id"])
assert ws.deck()["ordre"] == ["d.yacmcard", "c.yacmcard", "b.yacmcard", "a.yacmcard"], ws.deck()["ordre"]        # juste après la carte qui la précédait (c)
assert di.quantite(ws.deck(), "b.yacmcard") == 4 and di.quantite(ws.deck(), "a.yacmcard") == 3
# supprimer plusieurs cartes d'un coup puis annuler : chacune reprend sa place
ws.delete_card(ws.project / "c.yacmcard")
ws.delete_card(ws.project / "b.yacmcard")
assert ws.deck()["ordre"] == ["d.yacmcard", "a.yacmcard"]
for op in [o for o in ws.journal.history_ops() if o["label"] == "Suppression d'une carte"][:2]:       # les deux suppressions qu'on vient de faire
    ws.undo_op(op["id"])
assert sorted(ws.deck()["ordre"]) == ["a.yacmcard", "b.yacmcard", "c.yacmcard", "d.yacmcard"] and di.quantite(ws.deck(), "b.yacmcard") == 4, ws.deck()["ordre"]
print("OK test_deck_purge")
