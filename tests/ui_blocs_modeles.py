"""Modèles de blocs dans l'éditeur de type : lecture et réglage d'un conteneur (modèles, réglages, éléments suivis « comme sur la carte »), refus sans rien écrire, fenêtre des modèles."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QPushButton
app = QApplication.instance() or QApplication([])
from yacm_app.dialogs.blocs_dialog import BlocsDialog
from yacm_app.dialogs.element_dialog import ElementDialog
from yacm_engine import Pack, recettes as rc, render_card, types_perso as tp
from yacm_engine.check import check_pack
from yacm_engine.types_perso import blocs as bl

dossier = Path(tempfile.mkdtemp()) / "cartes_classiques"
shutil.copytree(ROOT / "exemples" / "cartes_classiques", dossier)
(dossier / "collections").mkdir()
(dossier / "collections" / "couleurs.json").write_text(json.dumps({"nom": "Couleurs", "autre": "Autre…", "entrees": [
    {"valeur": "c", "libelle": "Coeur", "image": "coeur_grand.png"}, {"valeur": "p", "libelle": "Pique", "image": "pique_grand.png"}]}), encoding="utf-8")
pk = Pack(dossier, user=Path(tempfile.mkdtemp()))
nid = tp.dupliquer(pk, "carte_jeu", "Test", "test")
assert "blocs_libres" in rc.charger(pk)
sym = tp.ajouter_element(pk, nid, "collection_images", {"nom": "Couleur", "collection": "couleurs"})
iid = tp.ajouter_element(pk, nid, "blocs_libres", {"nom": "Capacités"})
assert not check_pack(pk), check_pack(pk)

# --- lecture
info = tp.lire_element(pk, nid, iid)["blocs"]
assert list(info["modeles"]) == ["bloc"] and info["reglages"] == {"espacement": 12, "taille_max": 40, "taille_min": 24}, info
assert [c[0] for c in info["collections"]] == ["couleurs"] and sym in [s[0] for s in info["sources"]] and iid not in [s[0] for s in info["sources"]]
assert tp.lire_element(pk, nid, sym)["blocs"] is None                                  # un autre élément n'a pas de modèles

# --- identifiants et modèles neufs
assert bl.identifiant_libre("Dégâts élevés", set()) == "degats_eleves" and bl.identifiant_libre("Texte", {"texte", "texte_2"}) == "texte_3"
mid, mod = bl.modele_neuf("Attaque", {"bloc": {}}); assert mid == "attaque" and mod["lignes"][0]["champs"][0]["id"] == "texte"

# --- réglage valide : deux modèles, symboles qui suivent la couleur de la carte, réglages du conteneur
modeles = {"attaque": {"nom": "Attaque", "lignes": [{"champs": [{"id": "cout", "type": "symboles", "collection": "couleurs", "carte": sym, "defaut": [f"@carte.{sym}"], "libelle": "Coût"},
                                                              {"id": "nom", "type": "texte", "souple": True, "gras": True, "libelle": "Nom"}]},
                                        {"champs": [{"id": "texte", "type": "texte_riche", "libelle": "Texte"}]}]},
           "trait": {"nom": "Trait", "lignes": [{"champs": [{"type": "separateur"}]}, {"champs": [{"id": "t", "type": "texte", "couleur": "#8a1010"}]}]}}
tp.regler_element(pk, nid, iid, blocs={"modeles": modeles, "reglages": {"espacement": 20, "taille_max": 50}})
ent = pk.types[nid]["graphe"][iid]["entrees"]
assert list(ent["modeles"]) == ["attaque", "trait"] and ent["espacement"] == 20 and ent["taille_max"] == 50
assert ent["contexte"] == {sym: {"lien": [sym, "valeur"]}}, ent["contexte"]
pile = pk.types[nid].get("pile") or list(pk.types[nid]["graphe"])
assert pile.index(sym) < pile.index(iid)                                                 # l'élément suivi est évalué avant le conteneur
assert not check_pack(pk), check_pack(pk)
blocs = [{"id": "a", "modele": "attaque", "actif": True, "valeurs": {"cout": [f"@carte.{sym}", "p"], "nom": "Griffe", "texte": "Dégâts."}}, {"id": "t", "modele": "trait", "actif": True, "valeurs": {"t": "Rare"}}]
img, rep = render_card({"type": nid, "valeurs": {f"{iid}.blocs": blocs}}, pk, with_report=True)
assert not rep.warnings, rep.warnings
assert any(i["key"] == f"{iid}#a" for i in rep.items)

# --- refus : rien n'est écrit
avant = json.dumps(pk.types[nid]["graphe"][iid]["entrees"], sort_keys=True)
mauvais = [({"nom": "X", "lignes": [{"champs": [{"id": "a", "type": "bidule"}]}]}, "type de champ"),
           ({"nom": "X", "lignes": [{"champs": [{"id": "a", "type": "texte"}, {"id": "a", "type": "texte"}]}]}, "double"),
           ({"nom": "X", "lignes": [{"champs": [{"id": "a", "type": "symboles", "collection": "absente"}]}]}, "collection"),
           ({"nom": "X", "lignes": [{"champs": [{"id": "a", "type": "texte", "taille": 9}]}]}, "taille"),
           ({"nom": "X", "lignes": [{"champs": [{"id": "a", "type": "texte", "couleur": "rouge"}]}]}, "couleur"),
           ({"nom": "X", "lignes": [{"champs": [{"id": "a", "type": "texte", "carte": "inconnu"}]}]}, "carte"),
           ({"nom": "X", "lignes": []}, "ligne"), ({"nom": " ", "lignes": [{"champs": [{"id": "a", "type": "texte"}]}]}, "invalide")]
for m, mot in mauvais:
    try: tp.regler_element(pk, nid, iid, blocs={"modeles": {"x": m}}); raise SystemExit(f"refus attendu : {mot}")
    except ValueError as exc: assert mot in str(exc), (mot, exc)
for r in ({"espacement": 999}, {"taille_min": 60}):
    try: tp.regler_element(pk, nid, iid, blocs={"reglages": r}); raise SystemExit(f"refus attendu : {r}")
    except ValueError: pass
try: tp.regler_element(pk, nid, iid, blocs={"modeles": {}}); raise SystemExit("refus attendu : aucun modèle")
except ValueError: pass
try: tp.regler_element(pk, nid, sym, blocs={"modeles": modeles}); raise SystemExit("refus attendu : pas un conteneur")
except ValueError: pass
assert json.dumps(pk.types[nid]["graphe"][iid]["entrees"], sort_keys=True) == avant

# --- fenêtre des modèles (pilotée comme à la main)
info = tp.lire_element(pk, nid, iid)
dlg = ElementDialog(info, None, [])
assert any(b.text() == "Modèles de blocs…" for b in dlg.findChildren(QPushButton))
b = BlocsDialog(info["blocs"])
assert [b.liste.itemText(i) for i in range(b.liste.count())] == ["Attaque", "Trait"]
b.liste.setCurrentIndex(0)
assert b.arbre.topLevelItemCount() == 2 and b.arbre.topLevelItem(0).childCount() == 2
b._choisir((0, 0))                                                                       # le champ « Coût »
assert b._champ()["id"] == "cout" and b.f_carte.currentData() == sym and b.f_defaut.isChecked()
b.f_libelle.setText("Énergies"); b._lire_champ(); assert b.modeles["attaque"]["lignes"][0]["champs"][0]["libelle"] == "Énergies"
b.f_carte.setCurrentIndex(0); b._lire_champ()
assert "carte" not in b._champ() and "defaut" not in b._champ()                          # plus de lien avec la carte : plus de valeur par défaut
assert b.f_police.count() > 1 and b.f_police.itemData(0) == ""                                # « police des blocs » puis les polices du pack et du système
fam = b.f_police.itemData(1)
b.f_police.setCurrentIndex(1); b._lire_champ(); assert b._champ()["police"] == fam
b.f_police.setCurrentIndex(0); b._lire_champ(); assert "police" not in b._champ()
b._couleur_choisie({"type": "couleur", "couleur": "#aa0000"}); assert b._champ()["couleur"] == "#aa0000"        # le sélecteur de couleur des autres éléments
b._choisir((0, 1)); b._choisir((0, 0)); assert b._couleur == "#aa0000"
b._couleur_choisie({}); assert "couleur" not in b._champ()                                                       # « × » : la couleur des blocs
b._ajouter_ligne(); n = len(b._lignes())
b._ajouter_champ("symboles"); assert b._champ()["type"] == "symboles" and b._champ()["collection"] == "couleurs"
b._ajouter_champ("separateur"); assert b._lignes()[n - 1]["champs"][-1] == {"type": "separateur"}
b._deplacer(-1); b._retirer()
b.r["taille_min"].setValue(20); b._ok()
assert b.resultat["reglages"]["taille_min"] == 20 and list(b.resultat["modeles"]) == ["attaque", "trait"]
tp.regler_element(pk, nid, iid, blocs=b.resultat)                                        # ce que la fenêtre produit est accepté par le moteur
mauvais = json.loads(json.dumps(b.resultat)); mauvais["modeles"]["attaque"]["lignes"][0]["champs"][0]["police"] = 12
try:
    tp.regler_element(pk, nid, iid, blocs=mauvais); raise SystemExit("police invalide acceptée")
except ValueError:
    pass
assert not check_pack(pk), check_pack(pk)

# --- une image absente d'une entrée de collection n'empêche pas d'ouvrir le pack (avertissement, pas erreur)
(dossier / "collections" / "orphelines.json").write_text(json.dumps({"nom": "Orphelines", "entrees": [
    {"valeur": "x", "libelle": "X", "image": "COLLECTIONS/orphelines/x-1.png"}]}), encoding="utf-8")
pk2 = Pack(dossier, user=Path(tempfile.mkdtemp()))
assert not [e for e in pk2.errors if "orphelines" in e.lower()], pk2.errors
assert not [e for e in check_pack(pk2) if "orphelines" in e.lower()], check_pack(pk2)
print("OK")

# --- robustesse : entrées mal formées refusées avec un ValueError (jamais un plantage), rien n'est écrit
avant = json.dumps(pk.types[nid]["graphe"][iid]["entrees"], sort_keys=True)
for mauvais in ({"reglages": {"inconnu": 3}}, {"reglages": {"espacement": "12"}}, {"reglages": {"espacement": True}},
                {"modeles": {"x": "pas un modèle"}}, {"modeles": {"x": {"nom": "X", "lignes": ["ligne"]}}},
                {"modeles": {"x": {"nom": "X", "lignes": [{"champs": ["champ"]}]}}},
                {"modeles": {"x": {"nom": "X", "lignes": [{"champs": [{"id": "a", "type": "texte", "taille": "2"}]}]}}}):
    try:
        tp.regler_element(pk, nid, iid, blocs=mauvais); raise SystemExit(f"accepté : {mauvais}")
    except ValueError:
        pass
assert json.dumps(pk.types[nid]["graphe"][iid]["entrees"], sort_keys=True) == avant
print("OK robustesse")
