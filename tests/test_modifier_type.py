"""`modifier_type` : une erreur n'écrit rien et ne fait pas de version ; un succès sauvegarde, écrit et recharge. `regler_element` : réglage inconnu refusé."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine.pack import Pack
from yacm_engine import types_perso as tp

u = Path(tempfile.mkdtemp())
try:
    pk = Pack(ROOT / "PACKS" / "warhammer_quest", user=u)
    nid = tp.dupliquer(pk, "equipement", "Essai", "essai")
    iid = tp.elements_ordonnes(pk, nid)[0]
    avant = (tp.dossier_de(pk, nid) / "type.json").read_text(encoding="utf-8")
    n_versions = len(tp.versions(pk, nid))
    # erreur dans le bloc : rien d'écrit, pas de version
    try:
        with tp.modifier_type(pk, nid, "essai") as m:
            m.g[iid]["nom"] = "CHANGÉ"
            raise ValueError("boum")
    except ValueError:
        pass
    assert (tp.dossier_de(pk, nid) / "type.json").read_text(encoding="utf-8") == avant
    assert len(tp.versions(pk, nid)) == n_versions
    # succès : écrit, version de sécurité, pack rechargé
    with tp.modifier_type(pk, nid, "avant essai") as m:
        m.g[iid]["nom"] = "Nouveau nom"
    assert pk.types[nid]["graphe"][iid]["nom"] == "Nouveau nom"
    assert len(tp.versions(pk, nid)) == n_versions + 1
    # annuler : rien n'est écrit
    with tp.modifier_type(pk, nid, "rien") as m:
        m.annuler()
    assert len(tp.versions(pk, nid)) == n_versions + 1
    # un réglage invalide n'écrit rien
    for mauvais in ({"etat": "peut-être"}, {"nom": "  "}, {"emplacement_actif": "ailleurs"}):
        try:
            tp.regler_element(pk, nid, iid, **mauvais); raise AssertionError(mauvais)
        except ValueError:
            pass
    assert len(tp.versions(pk, nid)) == n_versions + 1 and pk.types[nid]["graphe"][iid]["nom"] == "Nouveau nom"
    try:
        tp.regler_element(pk, nid, iid, couleur="rouge"); raise AssertionError
    except TypeError:
        pass
    # un texte prédéfini = une liste (`_sel`) + un affichage : les flèches et « définitif » valent pour les deux
    from yacm_engine.uimodel import instances
    a = tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Liste A", "options": "Un\nDeux"})
    b = tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Liste B", "options": "X\nY"})
    ordre = lambda: [i["id"] for i in instances(pk, nid, tout=True) if i["id"] in (a + "_sel", b + "_sel")]
    liste = tp.elements_ordonnes(pk, nid)
    assert liste.index(a) < liste.index(b) and ordre() == [a + "_sel", b + "_sel"]
    while tp.elements_ordonnes(pk, nid).index(b) > 0:
        tp.deplacer_element(pk, nid, b, -1)
    assert ordre() == [b + "_sel", a + "_sel"], "la liste déroulante se déplace dans l'onglet Contenu"
    assert tp.elements_ordonnes(pk, nid).index(b) < tp.elements_ordonnes(pk, nid).index(a)
    assert "contenu" in tp.lire_element(pk, nid, a)["categories"]
    tp.regler_element(pk, nid, a, fixe=["contenu"])
    assert not next(i for i in instances(pk, nid) if i["id"] == a + "_sel")["champs"], "définitif : la liste n'est plus modifiable sur une carte"
    assert next(i for i in instances(pk, nid, tout=True) if i["id"] == a + "_sel")["champs"]
    # renommer un élément renomme aussi ses éléments de service : c'est le titre du champ affiché dans l'onglet Contenu
    tp.regler_element(pk, nid, b, nom="Rareté")
    assert pk.types[nid]["graphe"][b + "_sel"]["nom"] == "Rareté" and pk.types[nid]["graphe"][b]["nom"] == "Rareté"
    # choix « texte libre » : ajout, renommage, retrait ; la liste des choix éditables ne le montre pas
    assert tp.lire_element(pk, nid, b)["choix"]["libre"] is None
    tp.regler_element(pk, nid, b, texte_libre="Autre…")
    opts = pk.types[nid]["graphe"][b + "_sel"]["entrees"]["options"]
    assert opts[-1] == {"valeur": "libre", "libelle": "Autre…", "libre": True} and len(opts) == 3
    info = tp.lire_element(pk, nid, b)["choix"]
    assert info["libre"] == "Autre…" and len(info["options"]) == 2
    tp.regler_element(pk, nid, b, choix_liste=[{"valeur": o["valeur"], "libelle": o["libelle"], "texte": o["texte"]} for o in info["options"]])
    assert pk.types[nid]["graphe"][b + "_sel"]["entrees"]["options"][-1]["libre"], "modifier la liste garde le texte libre"
    tp.regler_element(pk, nid, b, texte_libre="Au choix")
    assert tp.lire_element(pk, nid, b)["choix"]["libre"] == "Au choix"
    tp.regler_element(pk, nid, b, texte_libre="")
    assert tp.lire_element(pk, nid, b)["choix"]["libre"] is None and len(pk.types[nid]["graphe"][b + "_sel"]["entrees"]["options"]) == 2
    try:
        tp.regler_element(pk, nid, iid, texte_libre="x"); raise AssertionError
    except ValueError:
        pass
    # l'état « éditeur » appartient au pack, pas à un global
    assert not pk.edition
    tp.carte_modele(pk, next(s for s, st in pk.styles.items() if st.get("type") == nid and st.get("variante")))
    assert nid in pk.edition
    tp.fin_edition(pk)
    assert not pk.edition
    print("OK test_modifier_type")
finally:
    shutil.rmtree(u, ignore_errors=True)
