"""Lot 3 de l'éditeur de type : recettes du pack, ordre des éléments, état par défaut, liste de choix modifiable."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage
from yacm_engine.pack import Pack
from yacm_engine import types_perso as tp, recettes as rc, uimodel
from yacm_engine.check import check_pack

u = Path(tempfile.mkdtemp())
try:
    pk = Pack(ROOT / "PACKS" / "warhammer_quest", user=u)
    nid = tp.dupliquer(pk, "pouvoir", "Test", "test")
    assert {"pastille_or", "restriction_classe"} <= set(rc.charger(pk))
    # --- recettes du pack : elles créent les nœuds du pack, déplaçables et réglables
    tp.ajouter_element(pk, nid, "pastille_or", {"nom": "Or"})
    tp.ajouter_element(pk, nid, "restriction_classe", {"nom": "Classes"})
    assert not check_pack(pk), check_pack(pk)
    ins = {i["id"]: i for i in uimodel.instances(pk, nid)}
    assert ins["or"]["calque"] and [c["cle"] for c in ins["or"]["champs"]] == ["valeur"]
    assert ins["classes"]["calque"] and [c["cle"] for c in ins["classes"]["champs"]] == ["restriction"]
    assert tp.lire_element(pk, nid, "or")["etat"] == "option"

    # --- ordre d'AFFICHAGE des éléments : un cran à la fois, sans toucher à la pile (ordre de calcul et de dessin)
    tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Rare", "options": "Commun\nRare"})
    tp.ajouter_element(pk, nid, "champ_sans_affichage", {"nom": "C"})
    tp.ajouter_element(pk, nid, "ligne_table", {"nom": "L", "element": "c", "table": {"colonnes": ["a"], "lignes": [{"cle": "1", "valeurs": ["x"]}]}, "saisie": "libre"})
    pile0 = list(pk.types[nid]["pile"])
    ordre = lambda: tp.elements_ordonnes(pk, nid)
    assert "rare_sel" not in ordre() and "l_tab" not in ordre() and "objets_dessus" not in ordre(), ordre()
    avant = ordre()
    assert tp.deplacer_element(pk, nid, "l", -1)
    assert ordre().index("l") == avant.index("l") - 1
    assert [x["id"] for x in uimodel.instances(pk, nid) if x["id"] in ordre()] == ordre(), "les onglets suivent la liste"
    assert tp.deplacer_element(pk, nid, "l", +1) and ordre() == avant
    assert pk.types[nid]["pile"] == pile0, "l'ordre de dessin / calcul ne bouge pas"
    assert tp.deplacer_element(pk, nid, ordre()[0], -1) is False and tp.deplacer_element(pk, nid, ordre()[-1], +1) is False
    tp.deplacer_element(pk, nid, "l", -1); tp.deplacer_element(pk, nid, "l", -1); tp.deplacer_element(pk, nid, "l", -1)
    assert not check_pack(pk), check_pack(pk)

    # --- ordre des champs dans un élément
    cles = tp.lire_element(pk, nid, "or")["ordre_champs"]
    tp.ajouter_element(pk, nid, "texte_riche", {"nom": "Notes"})
    tp.regler_element(pk, nid, "or", ordre_champs=list(reversed(cles)))
    ins = next(i for i in uimodel.instances(pk, nid) if i["id"] == "or")
    attendu = list(reversed(cles))
    assert [c["cle"] for c in ins["champs"] if c["cle"] in attendu] == attendu

    # --- état par défaut : écrit dans le type, et retiré des états propres aux variantes
    tp.regler_element(pk, nid, "rare", etat="option")
    assert tp.lire_element(pk, nid, "rare")["etat"] == "option" and pk.types[nid]["graphe"]["rare"]["etat"] == "option"
    try:
        tp.regler_element(pk, nid, "rare", etat="peut-être")
        raise AssertionError
    except ValueError:
        pass

    # --- liste de choix : ordre, ajout, retrait ; une valeur connue garde son identité
    tp.regler_element(pk, nid, "rare", choix_liste=[{"valeur": "Rare", "libelle": "Rare !"}, {"libelle": "Épique", "texte": "EPIC"}, {"valeur": "Commun", "libelle": "Commun"}])
    o = tp.lire_element(pk, nid, "rare")["choix"]["options"]
    assert [(x["valeur"], x["libelle"], x["texte"]) for x in o] == [("Rare", "Rare !", "Rare"), ("Épique", "Épique", "EPIC"), ("Commun", "Commun", "Commun")]
    tp.regler_element(pk, nid, "rare", choix_liste=[{"valeur": "Commun", "libelle": "Commun"}])
    assert len(tp.lire_element(pk, nid, "rare")["choix"]["options"]) == 1
    for mauvais in ([], [{"libelle": ""}]):
        try:
            tp.regler_element(pk, nid, "rare", choix_liste=mauvais)
            raise AssertionError
        except ValueError:
            pass
    a = u / "a.png"; QImage(10, 10, QImage.Format_ARGB32).save(str(a))
    tp.ajouter_element(pk, nid, "image_au_choix", {"nom": "Emblème", "options": [str(a)]})
    tp.regler_element(pk, nid, "embleme", choix_liste=[{"valeur": "a", "libelle": "A"}, {"libelle": "B", "fichier": str(a)}])
    o = tp.lire_element(pk, nid, "embleme")["choix"]["options"]
    assert [x["libelle"] for x in o] == ["A", "B"] and o[1]["apercu"] and Path(o[1]["apercu"]).is_file()
    imgs = sorted(x.name for x in (tp.dossier_de(pk, nid) / "images" / "PERSO").glob("embleme_choix_*"))
    assert imgs == ["embleme_choix_1.png"], imgs
    tp.regler_element(pk, nid, "embleme", choix_liste=[{"valeur": "a", "libelle": "A"}, {"valeur": "B", "libelle": "B"}, {"libelle": "C", "fichier": str(a)}])
    imgs = sorted(x.name for x in (tp.dossier_de(pk, nid) / "images" / "PERSO").glob("embleme_choix_*"))
    assert imgs == ["embleme_choix_1.png", "embleme_choix_2.png"], "nom déterministe, jamais d'écrasement"
    try:
        tp.regler_element(pk, nid, "embleme", choix_liste=[{"libelle": "Sans image"}])
        raise AssertionError
    except ValueError:
        pass
    assert not check_pack(pk), check_pack(pk)
    print("OK test_lot3")
finally:
    shutil.rmtree(u, ignore_errors=True)
