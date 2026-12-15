"""Lot 1 de l'éditeur de type : bibliothèque d'éléments (recettes), versions de sécurité (10, hors du dossier du type) et restauration, nœuds moteur pastille / champ."""
import os, shutil, sys, tempfile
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
    nid = tp.dupliquer(pk, "equipement", "Test", "test")
    rec = rc.charger(pk)
    assert {"texte_libre", "texte_riche", "texte_predefini", "champ_sans_affichage", "pastille", "image_fixe", "image_activable", "image_au_choix", "rectangle", "texte_courbe"} <= set(rec), set(rec)
    img_src = u / "a.png"
    QImage(60, 60, QImage.Format_ARGB32).save(str(img_src))
    img_b = u / "b.png"
    QImage(40, 40, QImage.Format_ARGB32).save(str(img_b))

    # --- chaque recette crée un élément qui se rend, se déplace (réglages dans toutes les variantes) et passe check_pack
    reponses = {"texte_libre": {"nom": "Sous-titre"}, "texte_riche": {"nom": "Notes"}, "texte_predefini": {"nom": "Rareté", "options": "Commun\nRare"},
                "champ_sans_affichage": {"nom": "Clé"}, "pastille": {"nom": "Valeur", "image": ""}, "image_fixe": {"nom": "Logo", "image": str(img_src)},
                "image_activable": {"nom": "Sceau", "image": str(img_src)}, "image_au_choix": {"nom": "Emblème", "options": [str(img_src), str(img_b)]},
                "rectangle": {"nom": "Bande"}, "texte_courbe": {"nom": "Arc"}}
    for rid, rep in reponses.items():
        iid = tp.ajouter_element(pk, nid, rid, rep)
        assert iid in pk.types[nid]["graphe"], rid
    assert not check_pack(pk), check_pack(pk)
    g = pk.types[nid]["graphe"]
    assert "rarete_sel" in g and g["rarete"]["entrees"]["texte"] == {"lien": ["rarete_sel", "texte"]}
    assert tp.auxiliaires(g) == {"rarete_sel"}
    assert (u / "types_perso" / nid / "images" / "PERSO" / "logo_image.png").is_file() and (u / "types_perso" / nid / "images" / "PERSO" / "valeur_image.png").is_file()
    # déplaçables : la position / zone est écrite dans chaque variante
    mm = sty.managed_map(pk, nid)
    for adr in ("sous_titre.zone", "notes.zone", "valeur.zone", "logo.zone", "sceau.zone", "embleme.zone", "bande.rect", "bande.peinture", "valeur.police"):
        assert adr in mm, adr
        for sid, st in tp.styles_du_type(pk, nid).items():
            if st.get("variante"):
                assert adr in (st.get("valeurs") or {}), (adr, sid)
    cal = {i["id"] for i in uimodel.instances(pk, nid) if i["calque"]}
    assert {"sous_titre", "valeur", "logo", "sceau", "bande"} <= cal
    # le contenu : texte libre, pastille, champ, liste ; l'élément « activable » a son état
    cd = sty.content_defaults(pk, nid)
    assert "cle.valeur" in cd and "valeur.valeur" in cd and "rarete_sel.choix" in cd
    assert uimodel.element_keys(pk, nid)["sceau"]["defaut"] == "option"
    sid = sorted(sty.variants_of(pk, nid))[0]
    carte = sty.new_card(pk, sid)
    carte["valeurs"]["valeur.valeur"] = "12"
    im, rep = render_card(carte, pk, with_report=True)
    assert (im.width(), im.height()) == (780, 1230) and not rep.warnings, rep.warnings
    assert any("valeur" in str(it) for it in rep.items), "la pastille apparaît dans le rapport (déplaçable)"
    # souris : chaque image / pastille / rectangle est un objet du rapport, redimensionnable et tournant ; une rotation change le rendu
    items = {it["key"]: it for it in rep.items}
    for k in ("valeur", "logo", "bande", "embleme"):
        assert k in items and items[k]["resizable"] and items[k]["rotatable"], (k, items.get(k))
    for k in ("valeur", "logo", "sceau", "bande", "embleme"):
        assert uimodel.calques(pk, nid)[k]["rotation"] == f"{k}.rotation", k
        assert f"{k}.rotation" in sty.managed_map(pk, nid)
    carte["valeurs"]["bande.rotation"] = 15
    im2, rep2 = render_card(carte, pk, with_report=True)
    assert im2 != im and {it["key"]: it for it in rep2.items}["bande"]["rot"] == 15
    # case d'activation : dans Contenu pour un élément de la bibliothèque, déplaçable vers Style par l'engrenage
    def ou(iid):
        i = next(x for x in uimodel.instances(pk, nid) if x["id"] == iid)
        return ("contenu" if any(c["cle"] == "actif" for c in i["champs"]) else "") + ("style" if any(c["cle"] == "actif" for c in i["styles"]) else "")
    assert ou("sceau") == "contenu" and tp.lire_element(pk, nid, "sceau")["emplacement_actif"] == "contenu" and tp.lire_element(pk, nid, "sceau")["case_actif"]
    tp.regler_element(pk, nid, "sceau", emplacement_actif="style")
    assert ou("sceau") == "style" and "emplacement" not in pk.types[nid]["graphe"]["sceau"]
    tp.regler_element(pk, nid, "sceau", emplacement_actif="contenu")
    assert ou("sceau") == "contenu"
    assert ou("logo") == "" or ou("logo") == "style"          # une image fixe garde la règle du moteur (Style, visible seulement si optionnelle)
    # textes affichés : titre du champ et libellé de la case, nom interne inchangé ; vide = texte d'origine
    def libelle(iid, cle):
        i = next(x for x in uimodel.instances(pk, nid) if x["id"] == iid)
        return next(sp["libelle"] for sp in i["champs"] + i["styles"] if sp["cle"] == cle)
    lib = {l["cle"]: l for l in tp.lire_element(pk, nid, "sceau")["libelles"]}
    assert lib["actif"]["actuel"] == "Sceau" and lib["actif"]["genre"] == "case d'affichage"
    lt = {l["cle"]: l for l in tp.lire_element(pk, nid, "sous_titre")["libelles"]}
    assert lt["texte"]["actuel"] == "Sous-titre" and {"peinture", "police"} <= set(lt)
    tp.regler_element(pk, nid, "sceau", libelles={"actif": "C'est un élément rare"})
    tp.regler_element(pk, nid, "sous_titre", nom="Sous-titre 2", libelles={"texte": "Rareté de l'élément", "peinture": "Couleur du sous-titre"})
    assert libelle("sceau", "actif") == "C'est un élément rare" and libelle("sous_titre", "texte") == "Rareté de l'élément" and libelle("sous_titre", "peinture") == "Couleur du sous-titre"
    assert pk.types[nid]["graphe"]["sous_titre"]["nom"] == "Sous-titre 2" and pk.types[nid]["graphe"]["sceau"]["nom"] == "Sceau"
    tp.regler_element(pk, nid, "sous_titre", libelles={"texte": "", "peinture": ""})
    assert libelle("sous_titre", "texte") == "{nom}" and libelle("sous_titre", "peinture") == "{nom}"
    try:
        tp.regler_element(pk, nid, "sceau", libelles={"inconnu": "x"})
        raise SystemExit("champ inconnu accepté")
    except ValueError:
        pass
    assert not check_pack(pk), check_pack(pk)
    # suppression : l'élément de service part avec son élément
    tp.supprimer_bloc(pk, nid, "rarete")
    assert "rarete" not in pk.types[nid]["graphe"] and "rarete_sel" not in pk.types[nid]["graphe"]
    assert not check_pack(pk), check_pack(pk)

    # --- erreurs claires
    for rid, rep in (("image_fixe", {"nom": "X", "image": ""}), ("texte_predefini", {"nom": "Y", "options": "  \n "}), ("texte_libre", {"nom": " "}), ("inconnue", {"nom": "Z"})):
        try:
            tp.ajouter_element(pk, nid, rid, rep)
            raise SystemExit(f"{rid} aurait dû échouer")
        except ValueError:
            pass

    # --- versions de sécurité : au plus 10, hors du dossier du type, jamais embarquées, restauration exacte
    vs = tp.versions(pk, nid)
    assert 0 < len(vs) <= tp.GARDER and (u / "versions_types" / nid).is_dir() and not (u / "types_perso" / nid / "versions_types").exists()
    avant = tp._empreinte_dossier(u / "types_perso" / nid)
    ancien_nb = len(pk.types[nid]["graphe"])
    for i in range(14):
        tp.ajouter_element(pk, nid, "texte_libre", {"nom": f"T{i}"})
    assert len(tp.versions(pk, nid)) == tp.GARDER
    n_nouvelles = len(pk.types[nid]["graphe"])
    assert n_nouvelles == ancien_nb + 14
    plus_ancienne = tp.versions(pk, nid)[-1]["nom"]
    tp.restaurer(pk, nid, plus_ancienne)
    assert len(pk.types[nid]["graphe"]) < n_nouvelles and nid in pk.types
    assert tp.versions(pk, nid)[0]["motif"].startswith("avant restauration"), [v["nom"] for v in tp.versions(pk, nid)]         # l'état d'avant la restauration est gardé : rien n'est perdu
    # rien n'a changé depuis la dernière version : pas de copie en double
    tp.sauvegarder(pk, nid, "x")
    n = len(tp.versions(pk, nid))
    assert tp.sauvegarder(pk, nid, "y") is None and len(tp.versions(pk, nid)) == n
    try:
        tp.restaurer(pk, nid, "inexistante")
        raise SystemExit("restauration inconnue acceptée")
    except ValueError:
        pass
    # le type restauré se charge et se rend
    pk2 = Pack(PACK, user=u)
    assert nid in pk2.types and not check_pack(pk2)
    # les versions de sécurité ne voyagent jamais dans un deck (même en embarquement complet)
    from yacm_engine import fichiers
    assert tp.versions(pk, nid)
    pk2 = Pack(PACK, user=u)
    for niveau in ("complet", "minimal"):
        fs = fichiers.pack_files(pk2, niveau, [sty.new_card(pk2, sorted(sty.variants_of(pk2, nid))[0])])
        assert fs and not any("versions_types" in k or "versions_types" in str(v) for k, v in fs.items()), niveau
    print("OK test_bibliotheque")
finally:
    shutil.rmtree(u, ignore_errors=True)
