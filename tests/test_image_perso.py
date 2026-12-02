"""Image personnalisée d'une liste d'images : réglage `image_libre` (ajout, renommage, retrait, refus sur une liste de textes), rendu de l'image choisie
par l'utilisateur, choix inchangé = image de la liste, image absente = rien dessiné, interface du champ, le type voyage dans un deck."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QColor
from yacm_engine.pack import Pack
from yacm_engine import types_perso as tp, styles as sty, uimodel
from yacm_engine.graph import render_card
from yacm_engine.check import check_pack

PACK = ROOT / "PACKS" / "warhammer_quest"
u = Path(tempfile.mkdtemp())


def plein(chemin, couleur):
    im = QImage(40, 40, QImage.Format_ARGB32)
    im.fill(QColor(couleur))
    im.save(str(chemin))


try:
    pk = Pack(PACK, user=u)
    nid = tp.dupliquer(pk, "equipement", "Image perso", "image_perso")
    a, b, perso = u / "a.png", u / "b.png", u / "perso.png"
    plein(a, "#ff0000"); plein(b, "#00ff00"); plein(perso, "#0000ff")
    tp.ajouter_element(pk, nid, "image_au_choix", {"nom": "Emblème", "options": [{"fichier": str(a), "nom": "Rouge"}, {"fichier": str(b), "nom": "Vert"}]})
    assert tp.lire_element(pk, nid, "embleme")["choix"]["libre"] is None, "pas d'image personnalisée par défaut"

    # --- réglage : ajout, renommage, retrait
    tp.regler_element(pk, nid, "embleme", image_libre="Mon image")
    ch = tp.lire_element(pk, nid, "embleme")["choix"]
    assert ch["libre"] == "Mon image" and [o["libelle"] for o in ch["options"]] == ["Rouge", "Vert"], "le choix libre n'est pas dans la liste des images"
    opts = pk.types[nid]["graphe"]["embleme"]["entrees"]["options"]
    libres = [o for o in opts if o.get("libre")]
    assert len(libres) == 1 and libres[0]["valeur"] == "perso"
    assert not check_pack(pk), check_pack(pk)
    tp.regler_element(pk, nid, "embleme", image_libre="Autre")
    assert tp.lire_element(pk, nid, "embleme")["choix"]["libre"] == "Autre"
    assert sum(1 for o in pk.types[nid]["graphe"]["embleme"]["entrees"]["options"] if o.get("libre")) == 1, "renommer ne duplique pas"
    tp.regler_element(pk, nid, "embleme", choix_liste=[{"valeur": o["valeur"], "libelle": o["libelle"]} for o in tp.lire_element(pk, nid, "embleme")["choix"]["options"]])
    assert tp.lire_element(pk, nid, "embleme")["choix"]["libre"] == "Autre", "modifier la liste garde le choix libre"
    tp.regler_element(pk, nid, "embleme", image_libre="Mon image")

    # --- refus sur une liste de textes
    tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Rareté", "options": "Commun\nRare"})
    try:
        tp.regler_element(pk, nid, "rarete", image_libre="X")
        raise SystemExit("une liste de textes ne propose pas d'image personnalisée")
    except ValueError as exc:
        assert "liste d'images" in str(exc)

    # --- rendu
    sid = sorted(sty.variants_of(pk, nid))[0]
    carte = sty.new_card(pk, sid)
    ch = tp.lire_element(pk, nid, "embleme")["choix"]
    assert carte["valeurs"]["embleme.choix"] is None and carte["valeurs"]["embleme.perso"] == "", "la première image sert tant que rien n'est choisi"

    liste = render_card(carte, pk)
    carte["valeurs"]["embleme.choix"] = "perso"
    carte["valeurs"]["embleme.perso"] = "perso.png"
    (pk.user / "images").mkdir(parents=True, exist_ok=True)
    shutil.copy(perso, pk.user / "images" / "perso.png")
    avec = render_card(carte, pk)
    assert avec != liste, "choisir l'image personnalisée change la carte"
    carte["valeurs"]["embleme.perso"] = ""
    sans = render_card(carte, pk)
    carte["valeurs"]["embleme.choix"] = ch["options"][0]["valeur"]
    assert render_card(carte, pk) == liste, "revenir au choix de la liste redonne l'image de la liste"
    assert sans != avec

    # --- le champ de saisie est exposé dans Contenu avec le widget dédié
    inst = next(x for x in uimodel.instances(pk, nid) if x["id"] == "embleme")
    champ = next(c for c in inst["champs"] if c["cle"] == "perso")
    assert champ["widget"] == "image_perso" and champ.get("visible_si_libre") == "choix"

    # --- l'image de l'utilisateur citée par la carte voyage dans un deck (embarquement minimal)
    from yacm_engine.fichiers import pack_files
    (u / "images").mkdir(exist_ok=True)
    shutil.copy(perso, u / "images" / "perso.png")
    pk2 = Pack(PACK, user=u)
    carte2 = {"type": nid, "variante": sorted(sty.variants_of(pk2, nid))[0], "valeurs": {"embleme.choix": "perso", "embleme.perso": "perso.png"}}
    assert "images/perso.png" in pack_files(pk2, "minimal", [carte2]), "l'image personnalisée doit voyager avec la carte"

    # --- retrait
    tp.regler_element(pk, nid, "embleme", image_libre="")
    assert tp.lire_element(pk, nid, "embleme")["choix"]["libre"] is None
    assert not any(o.get("libre") for o in pk.types[nid]["graphe"]["embleme"]["entrees"]["options"])
    print("OK test_image_perso")
finally:
    shutil.rmtree(u, ignore_errors=True)
