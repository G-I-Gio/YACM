"""Lot 2 de l'éditeur de type : tables et sélecteurs. Scénario de référence (jets pour toucher d'après le Combat), saisie du sélecteur, clés exactes,
clé absente (rien d'affiché + avertissement), colonne / ligne, réglages de la table, renommage des choix, protection à la suppression."""
import os, shutil, sys, tempfile, json
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage
from yacm_engine.pack import Pack
from yacm_engine import types_perso as tp, recettes as rc, styles as sty, uimodel
from yacm_engine.graph import render_card
from yacm_engine.check import check_pack

PACK = ROOT / "PACKS" / "warhammer_quest"
u = Path(tempfile.mkdtemp())
try:
    pk = Pack(PACK, user=u)
    nid = tp.dupliquer(pk, "equipement", "Monstre test", "monstre_test")
    src = json.loads((PACK / "tables" / "jets_pour_toucher.json").read_text(encoding="utf-8"))
    table = {"colonnes": [str(i) for i in range(1, 11)], "lignes": [{"cle": k, "valeurs": v} for k, v in src["niveaux"].items()]}

    # --- scénario de référence : un champ « Combat », la ligne de dix valeurs, la valeur contre Combat 5
    tp.ajouter_element(pk, nid, "champ_sans_affichage", {"nom": "Combat"})
    tp.ajouter_element(pk, nid, "ligne_table", {"nom": "Jets pour toucher", "element": "combat", "table": table, "saisie": "numerique"})
    tp.ajouter_element(pk, nid, "valeur_table", {"nom": "Jet contre 5", "element": "combat", "table": table, "colonne": "5", "saisie": "numerique"})
    assert not check_pack(pk), check_pack(pk)
    g = pk.types[nid]["graphe"]
    assert {"combat", "jets_pour_toucher", "jets_pour_toucher_tab", "jet_contre_5", "jet_contre_5_tab"} <= set(g)
    assert tp.auxiliaires(g) >= {"jets_pour_toucher_tab", "jet_contre_5_tab"}
    sid = sorted(sty.variants_of(pk, nid))[0]
    carte = sty.new_card(pk, sid)
    assert carte["valeurs"]["combat.valeur"] == "1", "le sélecteur numérique démarre sur la première clé de la table"

    def rendre(v):
        carte["valeurs"]["combat.valeur"] = v
        return render_card(carte, pk, with_report=True)

    for combat in ("1", "5", "10"):
        img, rep = rendre(combat)
        assert not rep.warnings, (combat, rep.warnings)
    # la ligne et la colonne suivent le Combat ; les valeurs viennent de la table du pack
    par_cle = {k: v for k, v in src["niveaux"].items()}
    img1, _ = rendre("2"); img2, _ = rendre("6")
    assert img1 != img2
    # clé absente, « 4+ », « 04 » : rien d'affiché et un avertissement précis ; jamais d'exception
    for mauvais in ("11", "4+", "04", "abc"):
        img, rep = rendre(mauvais)
        assert any(f"« {mauvais} »" in w for w in rep.warnings), (mauvais, rep.warnings)
    img, rep = rendre("")
    assert not rep.warnings, "clé vide : pas d'avertissement"
    img, rep = rendre(" 4 ")
    assert not rep.warnings, "espaces autour de la clé ignorés"

    # --- saisie du sélecteur : numérique (bornes), liste (clés), libre
    def champ_combat():
        i = next(x for x in uimodel.instances(pk, nid) if x["id"] == "combat")
        return next(c for c in i["champs"] if c["cle"] == "valeur")
    c = champ_combat()
    assert c["widget"] == "nombre" and (c["min"], c["max"]) == (1, 10)
    tp.regler_element(pk, nid, "jets_pour_toucher", saisie="liste")
    c = champ_combat()
    assert c["widget"] == "choix" and [o["valeur"] for o in c["options"]] == [str(i) for i in range(1, 11)], "la première table du type décide de la saisie du sélecteur"
    tp.regler_element(pk, nid, "jets_pour_toucher", saisie="libre")
    assert champ_combat()["widget"] == "nombre", "la table suivante, restée numérique, reprend la main"
    tp.regler_element(pk, nid, "jet_contre_5", saisie="libre")
    assert champ_combat()["widget"] == "ligne"
    # le contenu : l'élément calculé n'a pas de saisie, une ligne grisée
    j = next(x for x in uimodel.instances(pk, nid) if x["id"] == "jets_pour_toucher")
    assert [(ch["widget"], ch["lie"]) for ch in j["champs"] if ch["widget"] != "format"] == [("info", None)] and "Combat" in next(ch for ch in j["champs"] if ch["widget"] == "info")["libelle"]
    assert sty.content_defaults(pk, nid).get("combat.valeur") == ""

    # --- réglages de la table : colonne, table modifiée, colonne supprimée refusée
    info = tp.lire_element(pk, nid, "jet_contre_5")
    assert info["table"]["colonne"] == "5" and info["table"]["selecteur"] == "Combat" and len(info["table"]["table"]["lignes"]) == len(src["niveaux"])
    tp.regler_element(pk, nid, "jet_contre_5", colonne="7")
    assert pk.types[nid]["graphe"]["jet_contre_5_tab"]["entrees"]["colonne"] == "7"
    try:
        tp.regler_element(pk, nid, "jet_contre_5", table={"colonnes": ["a"], "lignes": [{"cle": "1", "valeurs": ["x"]}]})
        raise SystemExit("colonne disparue acceptée")
    except ValueError as exc:
        assert "colonne" in str(exc)
    nt = {"colonnes": [str(i) for i in range(1, 11)], "lignes": [{"cle": "1", "valeurs": ["Z"] * 10}, {"cle": "2", "valeurs": ["Y"] * 10}]}
    tp.regler_element(pk, nid, "jet_contre_5", table=nt)
    assert [l["cle"] for l in pk.types[nid]["graphe"]["jet_contre_5_tab"]["entrees"]["table"]["lignes"]] == ["1", "2"]

    # --- changer le sélecteur depuis l'engrenage : un autre élément ; pas soi-même, pas un élément qui lit cette table (cycle)
    tp.ajouter_element(pk, nid, "champ_sans_affichage", {"nom": "Adversaire"})
    info = tp.lire_element(pk, nid, "jet_contre_5")["table"]
    cands = [i for i, _ in info["candidats"]]
    assert "adversaire" in cands and "combat" in cands and "jet_contre_5" not in cands and "jets_pour_toucher" not in cands
    assert info["selecteur_id"] == "combat"
    tp.regler_element(pk, nid, "jet_contre_5", selecteur="adversaire")
    assert pk.types[nid]["graphe"]["jet_contre_5_tab"]["entrees"]["cle"] == {"lien": ["adversaire", "texte"]} and tp.lire_element(pk, nid, "jet_contre_5")["table"]["selecteur"] == "Adversaire"
    assert not check_pack(pk), check_pack(pk)
    cands2 = [i for i, _ in tp.lire_element(pk, nid, "jets_pour_toucher")["table"]["candidats"]]
    assert "jet_contre_5" in cands2, "une valeur calculée peut servir de clé à une autre table (enchaînement)"
    tp.regler_element(pk, nid, "jets_pour_toucher", selecteur="jet_contre_5")
    tp.ajouter_element(pk, nid, "valeur_table", {"nom": "Suite", "element": "jet_contre_5", "table": table, "colonne": "1"})       # lit « Jet contre 5 »
    assert "suite" not in [i for i, _ in tp.lire_element(pk, nid, "jet_contre_5")["table"]["candidats"]], "pas de cycle : « Suite » lit déjà « Jet contre 5 »"
    tp.supprimer_bloc(pk, nid, "suite")
    for cycle in ("jets_pour_toucher", "jet_contre_5"):
        try:
            tp.regler_element(pk, nid, "jet_contre_5", selecteur=cycle)
            raise SystemExit("cycle accepté")
        except ValueError as exc:
            assert "sélecteur" in str(exc)
    try:
        tp.regler_element(pk, nid, "jet_contre_5", selecteur="absent")
        raise SystemExit("sélecteur inconnu accepté")
    except ValueError:
        pass
    tp.regler_element(pk, nid, "jets_pour_toucher", selecteur="combat")
    tp.regler_element(pk, nid, "jet_contre_5", selecteur="combat")
    tp.supprimer_bloc(pk, nid, "adversaire")

    # --- tables invalides : messages clairs
    for mauvaise, mot in (({"colonnes": [], "lignes": []}, "colonne"), ({"colonnes": ["a", "a"], "lignes": [{"cle": "1"}]}, "même nom"),
                          ({"colonnes": ["a"], "lignes": []}, "aucune ligne"), ({"colonnes": ["a"], "lignes": [{"cle": "", "valeurs": ["1"]}]}, "pas de clé"),
                          ({"colonnes": ["a"], "lignes": [{"cle": "1", "valeurs": ["1"]}, {"cle": " 1", "valeurs": ["2"]}]}, "deux fois"), (None, "vide")):
        try:
            rc.normaliser_table(mauvaise)
            raise SystemExit(f"table invalide acceptée : {mauvaise}")
        except ValueError as exc:
            assert mot in str(exc), (mauvaise, str(exc))
    assert rc.normaliser_table({"colonnes": ["a", "b"], "lignes": [{"cle": 4, "valeurs": [1]}]}) == {"colonnes": ["a", "b"], "lignes": [{"cle": "4", "valeurs": ["1", ""]}]}
    for rid, rep in (("valeur_table", {"nom": "X", "element": "absent", "table": table, "colonne": "1"}), ("valeur_table", {"nom": "X", "element": "combat", "table": table, "colonne": "99"})):
        try:
            tp.ajouter_element(pk, nid, rid, rep)
            raise SystemExit("recette invalide acceptée")
        except ValueError:
            pass

    # --- protection : le sélecteur ne se retire pas tant qu'une table le lit ; retirer l'élément calculé retire sa table
    try:
        tp.supprimer_bloc(pk, nid, "combat")
        raise SystemExit("sélecteur retiré malgré une table qui le lit")
    except ValueError as exc:
        assert "retirez d'abord" in str(exc)
    tp.supprimer_bloc(pk, nid, "jets_pour_toucher")
    tp.supprimer_bloc(pk, nid, "jet_contre_5")
    assert not any(k.startswith(("jets_", "jet_c")) for k in pk.types[nid]["graphe"]) and not check_pack(pk)
    tp.supprimer_bloc(pk, nid, "combat")

    # --- table à clés non numériques : le sélecteur numérique devient une liste
    tp.ajouter_element(pk, nid, "champ_sans_affichage", {"nom": "Rareté"})
    tp.ajouter_element(pk, nid, "valeur_table", {"nom": "Prix", "element": "rarete", "saisie": "numerique",
                                                  "table": {"colonnes": ["or"], "lignes": [{"cle": "commun", "valeurs": ["10"]}, {"cle": "rare", "valeurs": ["100"]}]}, "colonne": "or"})
    i = next(x for x in uimodel.instances(pk, nid) if x["id"] == "rarete")
    cr = next(c for c in i["champs"] if c["cle"] == "valeur")
    assert cr["widget"] == "choix" and [o["valeur"] for o in cr["options"]] == ["commun", "rare"]
    assert sty.content_defaults(pk, nid)["rarete.valeur"] == "commun"

    # --- choix renommables : image au choix (nom affiché) et texte prédéfini (nom et texte)
    a = u / "a.png"; QImage(30, 30, QImage.Format_ARGB32).save(str(a))
    b = u / "b.png"; QImage(30, 30, QImage.Format_ARGB32).save(str(b))
    tp.ajouter_element(pk, nid, "image_au_choix", {"nom": "Emblème", "options": [{"fichier": str(a), "nom": "Épée"}, {"fichier": str(b), "nom": "Bouclier"}]})
    ch = tp.lire_element(pk, nid, "embleme")["choix"]
    assert all(o["apercu"] and Path(o["apercu"]).is_file() for o in ch["options"]), "chemin d'aperçu de chaque image"
    assert ch["genre"] == "image" and [o["libelle"] for o in ch["options"]] == ["Épée", "Bouclier"]
    valeur_epee = ch["options"][0]["valeur"]
    tp.regler_element(pk, nid, "embleme", choix={valeur_epee: {"libelle": "Lame"}})
    ch = tp.lire_element(pk, nid, "embleme")["choix"]
    assert [o["libelle"] for o in ch["options"]] == ["Lame", "Bouclier"] and ch["options"][0]["valeur"] == valeur_epee, "la valeur interne ne change pas"
    tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Rare", "options": "Commun\nRare"})
    ch = tp.lire_element(pk, nid, "rare")["choix"]
    assert ch["genre"] == "texte" and ch["cible"] == "rare_sel"
    tp.regler_element(pk, nid, "rare", choix={"Rare": {"libelle": "Très rare", "texte": "RARE !"}})
    o = tp.lire_element(pk, nid, "rare")["choix"]["options"][1]
    assert (o["libelle"], o["texte"], o["valeur"]) == ("Très rare", "RARE !", "Rare")
    assert not check_pack(pk), check_pack(pk)

    # --- mise en forme de la ligne entière : contour dans Style, gras/italique dans Contenu
    tp.ajouter_element(pk, nid, "ligne_table", {"nom": "Rang", "element": "rare_sel" if False else "rare", "table": {"colonnes": ["a", "b"], "lignes": [{"cle": "Rare", "valeurs": ["x", "y"]}]}, "saisie": "libre"})
    inst = next(i for i in uimodel.instances(pk, nid) if i["id"] == "rang")
    assert "contour" in [x["cle"] for x in inst["styles"]], "contour exposé sur la ligne"
    assert not check_pack(pk), check_pack(pk)

    # --- le type voyage dans un deck : la table est dans type.json
    pk2 = Pack(PACK, user=u)
    assert pk2.types[nid]["graphe"]["prix_tab"]["entrees"]["table"]["lignes"][1]["cle"] == "rare"
    print("OK test_tables")
finally:
    shutil.rmtree(u, ignore_errors=True)
