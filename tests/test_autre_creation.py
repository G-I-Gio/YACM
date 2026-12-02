"""Lot « cohérence des écrans » : le choix « Autre… » se propose dès l'ajout d'une liste (textes ou images), la recette « Texte fixe » donne un texte définitif.
Résultat identique à un ajout suivi du ⚙ ; sans la case, rien n'est ajouté."""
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

PACK = ROOT / "PACKS" / "warhammer_quest"
u = Path(tempfile.mkdtemp())
try:
    pk = Pack(PACK, user=u)
    nid = tp.dupliquer(pk, "equipement", "Autre creation", "autre_creation")
    a = u / "a.png"
    im = QImage(40, 40, QImage.Format_ARGB32); im.fill(QColor("#ff0000")); im.save(str(a))

    # --- liste de textes : sans, puis avec « Autre… »
    sans = tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Rang", "options": "Un\nDeux"})
    assert tp.lire_element(pk, nid, sans)["choix"]["libre"] is None
    avec = tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Titre prédéfini", "options": "Un\nDeux", "autre": "Autre…"})
    ch = tp.lire_element(pk, nid, avec)["choix"]
    assert ch["libre"] == "Autre…" and [o["libelle"] for o in ch["options"]] == ["Un", "Deux"], ch
    opts = pk.types[nid]["graphe"][avec + "_sel"]["entrees"]["options"]
    assert opts[-1] == {"valeur": "libre", "libelle": "Autre…", "libre": True}, opts
    # identique à un ajout suivi du ⚙
    ref = tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Rang bis", "options": "Un\nDeux"})
    tp.regler_element(pk, nid, ref, texte_libre="Autre…")
    assert pk.types[nid]["graphe"][ref + "_sel"]["entrees"]["options"][-1] == opts[-1]

    # --- liste de textes à nom affiché distinct du texte, doublons de nom, ligne vide
    dist = tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Distinct", "options": [{"libelle": "Bas", "texte": "Niveau 1"}, {"libelle": "Bas", "texte": ""}, {"libelle": "", "texte": "x"}]})
    ods = pk.types[nid]["graphe"][dist + "_sel"]["entrees"]["options"]
    assert [(o["valeur"], o["libelle"], o["texte"]) for o in ods] == [("Bas", "Bas", "Niveau 1"), ("Bas_", "Bas", "Bas")], ods

    # --- liste d'images
    img_sans = tp.ajouter_element(pk, nid, "image_au_choix", {"nom": "Emblème", "options": [{"fichier": str(a), "nom": "Rouge"}]})
    assert tp.lire_element(pk, nid, img_sans)["choix"]["libre"] is None
    img_avec = tp.ajouter_element(pk, nid, "image_au_choix", {"nom": "Emblème bis", "options": [{"fichier": str(a), "nom": "Rouge"}], "autre": "Autre…"})
    ch = tp.lire_element(pk, nid, img_avec)["choix"]
    assert ch["libre"] == "Autre…" and [o["libelle"] for o in ch["options"]] == ["Rouge"], ch
    o_img = pk.types[nid]["graphe"][img_avec]["entrees"]["options"]
    assert o_img[-1] == {"valeur": "perso", "libelle": "Autre…", "libre": True}, o_img

    # --- « Texte fixe » : définitif sur les cartes, écrit à la création
    fixe = tp.ajouter_element(pk, nid, "texte_fixe", {"nom": "Mention", "texte": "Édition 1995"})
    info = tp.lire_element(pk, nid, fixe)
    assert "contenu" in info["fixe"], info["fixe"]
    assert pk.types[nid]["graphe"][fixe]["entrees"]["texte"] == "Édition 1995"
    var = sorted(sty.variants_of(pk, nid))[0]
    carte = sty.new_card(pk, var)
    assert render_card(carte, pk) is not None
    inst = next(x for x in uimodel.instances(pk, nid) if x["id"] == fixe)
    assert not inst["champs"], "sur une carte, le texte fixe n'a rien à saisir"
    inst = next(x for x in uimodel.instances(pk, nid, tout=True) if x["id"] == fixe)
    assert any(c["cle"] == "texte" for c in inst["champs"]), "dans l'éditeur de type, son texte reste modifiable"

    print("OK test_autre_creation")
finally:
    shutil.rmtree(u, ignore_errors=True)
