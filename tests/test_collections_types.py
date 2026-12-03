"""Collections dans l'éditeur de type : les recettes « liste … d'une collection », la lecture pour l'engrenage, le refus de modifier la liste d'un élément (on modifie la collection),
et le partage : un type qui lit une collection reste lié au pack qui la fournit."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QColor
from yacm_engine import Pack, render_card, recettes as rc, types_perso as tp
from yacm_engine import collections_edition as ce
from yacm_engine.check import check_pack

dossier = Path(tempfile.mkdtemp()) / "cartes_classiques"
shutil.copytree(ROOT / "exemples" / "cartes_classiques", dossier)
(dossier / "collections").mkdir()
(dossier / "collections" / "couleurs.json").write_text(json.dumps({"nom": "Couleurs", "autre": "Autre…", "entrees": [
    {"valeur": "c", "libelle": "Coeur", "image": "coeur_grand.png"}, {"valeur": "p", "libelle": "Pique", "image": "pique_grand.png", "texte": "PIQUE"}]}), encoding="utf-8")
u = Path(tempfile.mkdtemp())
pk = Pack(dossier, user=u)
nid = tp.dupliquer(pk, "carte_jeu", "Test", "test")

recettes = rc.charger(pk)
assert {"collection_images", "collection_textes"} <= set(recettes), set(recettes)
i1 = tp.ajouter_element(pk, nid, "collection_images", {"nom": "Symbole", "collection": "couleurs"})
i2 = tp.ajouter_element(pk, nid, "collection_textes", {"nom": "Nom", "collection": "couleurs"})
g = pk.types[nid]["graphe"]
assert g[i1]["entrees"]["options"] == "$collections.couleurs" and g[i2 + "_sel"]["entrees"]["options"] == "$collections.couleurs"
zone = g[i1]["entrees"]["zone"]; assert zone[2] > 0 and zone[3] > 0, zone               # taille de départ = celle de la première image
assert not check_pack(pk), check_pack(pk)
for refus in ({"nom": "X", "collection": "absente"}, {"nom": "X"}):
    try: tp.ajouter_element(pk, nid, "collection_images", refus); raise SystemExit("collection inconnue attendue")
    except ValueError: pass

# --- lecture pour l'engrenage et le résumé
info = tp.lire_element(pk, nid, i1)["choix"]
assert info["collection"] == {"id": "couleurs", "nom": "Couleurs", "droits": {"ajouter": True, "modifier": True, "masquer": True, "supprimer": True}, "manquante": False, "peut_gerer": True, "gestion": True, "autre": "Autre…"}
assert [o["valeur"] for o in info["options"]] == ["c", "p"] and info["genre"] == "image" and info["libre"] == "Autre…" and info["options"][0]["apercu"]
assert tp.lire_element(pk, nid, i2)["choix"]["genre"] == "texte"
r = tp.resume_element(pk, nid, i1)
assert r["genre"] == "image" and r["n"] == 2 and r["autre"] is True, r
ce.masquer(pk, "couleurs", "p")
assert tp.resume_element(pk, nid, i1)["n"] == 1                                         # une entrée masquée n'est plus comptée

# --- la liste ne se modifie pas dans l'élément
for reglage in ({"choix_liste": [{"libelle": "Z", "fichier": str(ROOT / "exemples/cartes_classiques/images/coeur_petit.png")}]}, {"image_libre": "Autre"}):
    try: tp.regler_element(pk, nid, i1, **reglage); raise SystemExit("refus attendu")
    except ValueError as exc: assert "collection" in str(exc), exc
tp.regler_element(pk, nid, i1, nom="Symbole 2")                                         # le reste se règle comme d'habitude

# --- ⚙ « Autre… » propre à l'élément : retiré, renommé, ou celui de la collection
cible1 = tp.lire_element(pk, nid, i1)["choix"]["cible"]
jeton = lambda: pk.types[nid]["graphe"][cible1]["entrees"]["options"]
valeurs = lambda: [o["valeur"] for o in pk.token(jeton())]
assert jeton() == "$collections.couleurs" and valeurs()[-1] == "autre"
tp.regler_element(pk, nid, i1, autre_collection="")
assert jeton() == "$collections.couleurs#sans_autre" and "autre" not in valeurs() and tp.lire_element(pk, nid, i1)["choix"]["libre"] is None
assert tp.resume_element(pk, nid, i1)["autre"] is False and not check_pack(pk), check_pack(pk)
assert "autre" in [o["valeur"] for o in pk.token("$collections.couleurs")], "la collection garde son « Autre »"
assert tp.dependances(pk, pk.types[nid])["collections"] == ["couleurs"] and not tp.dependances(pk, pk.types[nid])["collections_absentes"]
tp.regler_element(pk, nid, i1, autre_collection="Mon autre")
assert jeton().endswith("#autre=Mon autre") and tp.lire_element(pk, nid, i1)["choix"]["libre"] == "Mon autre" and [o["libelle"] for o in pk.token(jeton())][-1] == "Mon autre"
tp.regler_element(pk, nid, i1, autre_collection="Autre…")
assert jeton() == "$collections.couleurs" and tp.lire_element(pk, nid, i1)["choix"]["libre"] == "Autre…"
carte = {"id": "k0", "type": nid, "valeurs": {}}
tp.regler_element(pk, nid, i1, autre_collection="")
rendu0, rep0 = render_card(carte, pk, 1.0, True); assert not rep0.warnings, rep0.warnings
tp.regler_element(pk, nid, i1, autre_collection="Autre…")

# la boîte de réglage : case « Autre » cochée par défaut ; décochée, elle règle l'élément ; rien de changé, rien de réglé
from PySide6.QtWidgets import QApplication
_app = QApplication.instance() or QApplication([])
from yacm_app.dialogs.element_dialog import ElementDialog
d = ElementDialog(tp.lire_element(pk, nid, i1), None)
assert d.texte_libre is not None and d.texte_libre.case.isChecked() and d.texte_libre.champ.text() == "Autre…"
d._ok(); assert "autre_collection" not in d.reglages, d.reglages
d = ElementDialog(tp.lire_element(pk, nid, i1), None); d.texte_libre.case.setChecked(False); d._ok()
assert d.reglages.get("autre_collection") == "", d.reglages
tp.regler_element(pk, nid, i1, **d.reglages)
d = ElementDialog(tp.lire_element(pk, nid, i1), None)
assert not d.texte_libre.case.isChecked(); tp.regler_element(pk, nid, i1, autre_collection="Autre…")

# --- ⚙ « autoriser la gestion depuis la carte » : réglage de l'élément, lu par la carte
from yacm_engine.uimodel import instances as ui_model
def champs_i1(): return [c for el in ui_model(pk, nid) if el["id"] in (i1, i1 + "_sel") for c in el["champs"] if c["widget"] == "choix"]
assert champs_i1() and all("gestion_collection" not in c for c in champs_i1())
tp.regler_element(pk, nid, i1, gestion_collection=False)
assert tp.lire_element(pk, nid, i1)["choix"]["collection"]["gestion"] is False and all(c.get("gestion_collection") is False for c in champs_i1()), champs_i1()
tp.regler_element(pk, nid, i1, gestion_collection=True)
assert tp.lire_element(pk, nid, i1)["choix"]["collection"]["gestion"] is True and "gestion_collection" not in (pk.types[nid]["graphe"][i1].get("ui") or {}) and all("gestion_collection" not in c for c in champs_i1())
try: tp.regler_element(pk, nid, "fond", gestion_collection=False); raise SystemExit("refus attendu : élément sans collection")
except (ValueError, KeyError): pass
assert pk.types[nid]["graphe"][i1]["nom"] == "Symbole 2"

# --- rendu : une entrée ajoutée par l'utilisateur est choisie sur une carte du type
im = QImage(30, 30, QImage.Format_ARGB32); im.fill(QColor("#123456")); im.save(str(u / "e.png"))
v = ce.ajouter(pk, "couleurs", "Étoile", image=str(u / "e.png"))
carte = {"id": "k", "type": nid, "valeurs": {f"{i1}.choix": v}}
rendu, rep = render_card(carte, pk, 1.0, True)
assert not rep.warnings, rep.warnings

# --- partage : le type reste lié au pack qui fournit la collection
f = tp.exporter(pk, nid, u / "t.yacmtype")
autre = Path(tempfile.mkdtemp()) / "cartes_classiques"; shutil.copytree(ROOT / "exemples" / "cartes_classiques", autre)
p2 = Pack(autre, user=Path(tempfile.mkdtemp()))
try:
    tp.importer(p2, f)
    refuse = False
except ValueError as exc:
    refuse = True
    assert "ollection" in str(exc) or "jeton" in str(exc), exc
assert refuse or any(i["etat"] != "ok" for i in p2.types_perso.values()), "un type qui lit une collection absente ne doit pas servir"
(autre / "collections").mkdir(); shutil.copy(dossier / "collections" / "couleurs.json", autre / "collections" / "couleurs.json")
p3 = Pack(autre, user=Path(tempfile.mkdtemp()))
assert tp.importer(p3, f) and not check_pack(p3)                                          # avec la même collection, l'import réussit
print("OK")
