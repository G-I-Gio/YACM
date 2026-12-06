"""Types personnels (yacm_engine/types_perso/) : copie indépendante d'un type du pack, fiche d'origine / compatibilité, vérification au chargement,
repli des cartes sur le type d'origine, suppression, jamais de remplacement d'un type du pack."""
import json, os, re, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine.pack import Pack
from yacm_engine import types_perso as tp, styles as sty, fichiers
from yacm_engine.graph import render_card
from yacm_engine.check import check_pack

PACK = ROOT / "PACKS" / "warhammer_quest"
u = Path(tempfile.mkdtemp())
try:
    pk = Pack(PACK, user=u)
    n0, s0 = len(pk.types), len(pk.styles)
    assert not pk.types_perso and not pk.types_indisponibles

    # --- copie : indépendante, avec ses variantes, fiche d'origine
    nid = tp.dupliquer(pk, "equipement", "Mon équipement", "mon_equipement")
    assert re.fullmatch(r"mon_equipement_[0-9a-f]{6}", nid) and nid in pk.types and len(pk.types) == n0 + 1 and len(pk.styles) == s0 + 2
    dossier = u / "types_perso" / nid
    assert (dossier / "type.json").is_file() and len(list((dossier / "styles").glob("*.json"))) == 2 and not (u / "types").exists()
    assert (dossier / "images").is_dir() and any((dossier / "images").rglob("*.png")), "images copiées dans le dossier du type"
    t = pk.types[nid]
    assert "herite" not in t and t["nom"] == "Mon équipement"
    assert set(t["graphe"]) == set(pk.types["equipement"]["graphe"]) and t.get("pile") == pk.types["equipement"].get("pile")
    fiche = t["perso"]
    assert fiche["origine"]["pack"] == "warhammer_quest" and fiche["origine"]["type"] == "equipement" and len(fiche["origine"]["empreinte"]) == 16
    assert fiche["compatible"]["mode"] in ("pack", "tous"), fiche["compatible"]
    vs = [s for s in pk.styles.values() if s.get("type") == nid]
    assert {s["perso"]["origine"]["style"] for s in vs} == {"equipement_achete", "equipement_base"} and all(s["variante"] for s in vs)
    assert pk.types_perso[nid]["etat"] == "ok" and not check_pack(pk), check_pack(pk)
    # le type d'origine et ses styles n'ont pas bougé
    assert "equipement" in pk.types and "equipement_base" in pk.styles
    # une carte du type copié se crée et se rend
    sid = sorted(sty.variants_of(pk, nid))[0]
    carte = sty.new_card(pk, sid)
    assert carte["type"] == nid
    img, rep = render_card(carte, pk, with_report=True)
    assert (img.width(), img.height()) == (780, 1230) and not rep.warnings, rep.warnings
    # indépendance : modifier le type d'origine (copie du pack en mémoire) ne touche pas la copie
    assert tp.empreinte(pk.types[nid]) != tp.empreinte(pk.types["equipement"])    # (id, nom, fiche différents)
    # une seconde copie du même nom reçoit un autre identifiant
    nid2 = tp.dupliquer(pk, "equipement", "Mon équipement", "mon_equipement")
    assert nid2 != nid and re.fullmatch(r"mon_equipement_[0-9a-f]{6}", nid2) and len(pk.styles) == s0 + 4

    # --- rechargé depuis le disque : mêmes types
    pk2 = Pack(PACK, user=u)
    assert nid in pk2.types and nid2 in pk2.types and pk2.types_perso[nid]["origine_type"] == "equipement"

    # --- un type du pack n'est jamais remplacé
    shutil.copytree(u / "types_perso" / nid, u / "types_perso" / "equipement")
    pk3 = Pack(PACK, user=u)
    assert pk3.types["equipement"].get("perso") is None and pk3.types["equipement"]["nom"] != "Mon équipement"
    assert any("déjà pris" in e for e in pk3.errors), pk3.errors
    shutil.rmtree(u / "types_perso" / "equipement")

    # --- nœud absent : le type est mis de côté, ses styles aussi, les cartes retombent sur le type d'origine
    f = u / "types_perso" / nid / "type.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    d["graphe"]["intrus"] = {"noeud": "noeud_qui_n_existe_pas"}
    f.write_text(json.dumps(d), encoding="utf-8")
    pk4 = Pack(PACK, user=u)
    assert nid not in pk4.types and nid in pk4.types_indisponibles and pk4.types_perso[nid]["etat"] == "indisponible"
    assert any("noeud_qui_n_existe_pas" in r for r in pk4.types_perso[nid]["raisons"])
    assert not any(s["id"] in pk4.styles for s in vs) and nid2 in pk4.types
    assert any(nid in e or "mis de côté" in e for e in pk4.errors)
    vieille = {**carte}
    rep_carte = pk4.upgrade(vieille)
    assert rep_carte["type"] == "equipement" and rep_carte["style_origine"]["id"] in pk4.styles, rep_carte["type"]
    assert rep_carte["variante"] in pk4.styles or rep_carte.get("variante") is None
    render_card(rep_carte, pk4)                                    # se rend sans planter
    assert pk4.upgrade({"type": "n_importe_quoi"})["type"] == "n_importe_quoi"
    d["graphe"].pop("intrus"); f.write_text(json.dumps(d), encoding="utf-8")
    assert nid in Pack(PACK, user=u).types                          # réparé : revient

    # --- fichier illisible
    (u / "types_perso" / "casse").mkdir(); (u / "types_perso" / "casse" / "type.json").write_text("{pas du json", encoding="utf-8")
    pk5 = Pack(PACK, user=u)
    assert any("illisible" in e for e in pk5.errors) and nid in pk5.types
    shutil.rmtree(u / "types_perso" / "casse")

    # --- compatibilité : un type réservé à un autre pack n'est pas proposé ici
    d["perso"]["compatible"] = {"mode": "liste", "packs": ["un_autre_pack"]}
    f.write_text(json.dumps(d), encoding="utf-8")
    pk6 = Pack(PACK, user=u)
    assert nid not in pk6.types and any("non prévu" in r for r in pk6.types_perso[nid]["raisons"])
    d["perso"]["compatible"] = {"mode": "tous", "packs": []}
    f.write_text(json.dumps(d), encoding="utf-8")
    assert nid in Pack(PACK, user=u).types
    # compatibilité calculée : uniquement des nœuds du moteur et aucune image du pack → « tous »
    mini = {"graphe": {"fond": {"noeud": "fond"}}}
    assert tp.compatibilite_auto(pk, tp.dependances(pk, mini))["mode"] == "tous"

    # --- le deck embarque un type personnel et le relit sans le dossier de l'utilisateur
    deck = u / "essai.yacmdeck"
    fichiers.write_deck(deck, {"nom": "e", "ordre": ["a"]}, {"a": carte}, pk, embarque="minimal")
    dest = Path(tempfile.mkdtemp())
    try:
        emb = Pack(fichiers.extract_pack(deck, dest))
        assert carte["type"] in emb.types
        render_card(carte, emb)
    finally:
        shutil.rmtree(dest, ignore_errors=True)

    # --- une seule variante : un type avec cette variante seule
    nv = tp.dupliquer(pk, "tresor", "Trésor du MJ", "tresor_du_mj", variante="tresor_donjon")
    sv = [s for s in pk.styles.values() if s.get("type") == nv]
    assert [s["perso"]["origine"]["style"] for s in sv] == ["tresor_donjon"] and pk.types[nv]["perso"]["origine"]["variante"] == "tresor_donjon"
    assert set(pk.types[nv]["graphe"]) == set(pk.types["tresor"]["graphe"]) and len(sty.variants_of(pk, "tresor")) == 3
    render_card(sty.new_card(pk, sv[0]["id"]), pk)
    for faux in ("tresor_classique_inexistant", "equipement_base"):          # inconnue / d'un autre type
        try:
            tp.dupliquer(pk, "tresor", "x", "x", variante=faux); raise AssertionError("variante invalide acceptée")
        except ValueError:
            pass
    assert tp.supprimer(pk, nv) >= 2
    # --- mode éditeur : la carte-modèle enregistrée dans le modèle
    sid_t = sorted(sty.variants_of(pk, nid))[0]
    modele = tp.carte_modele(pk, sid_t)
    assert modele["type"] == nid and not any(modele["verrous"].values())
    verrous_avant = json.loads(Path(pk.styles[sid_t]["_chemin"]).read_text(encoding="utf-8")).get("verrous")
    titre_adr = next(a for a in modele["valeurs"] if a.endswith(".texte") and a.startswith("titre"))
    modele["valeurs"][titre_adr] = "TITRE DU MODÈLE"
    zone_adr = "titre.zone"
    zone0 = list(modele["valeurs"][zone_adr]); modele["valeurs"][zone_adr] = [zone0[0] + 7, zone0[1] + 5, zone0[2], zone0[3]]
    etat_cle = next(iter(modele["etats"])); ancien_etat = modele["etats"][etat_cle]
    modele["etats"][etat_cle] = "non" if ancien_etat != "non" else "oui"
    tp.enregistrer_modele(pk, modele)
    neuve = sty.new_card(pk, sid_t)
    assert neuve["valeurs"][titre_adr] == "TITRE DU MODÈLE" and neuve["valeurs"][zone_adr][0] == zone0[0] + 7 and neuve["etats"][etat_cle] != ancien_etat
    assert json.loads(Path(pk.styles[sid_t]["_chemin"]).read_text(encoding="utf-8")).get("verrous") == verrous_avant, "les verrous du style ne sont pas touchés"
    assert not [e for e in pk.errors if "perso" in e.lower()]
    # le type d'origine du pack n'a pas bougé
    assert sty.new_card(pk, "equipement_base")["valeurs"][titre_adr] != "TITRE DU MODÈLE"
    # ajouter un bloc de texte : toutes les variantes l'ont, il se remplit et se rend
    iid = tp.ajouter_bloc_texte(pk, nid, "Sous-titre perso")
    assert iid == "sous_titre_perso" and iid in pk.types[nid]["graphe"] and iid in pk.types[nid]["pile"]
    for v in sty.variants_of(pk, nid):
        c = sty.new_card(pk, v)
        assert f"{iid}.texte" in c["valeurs"]
        c["valeurs"][f"{iid}.texte"] = "Bonjour"
        img, rep = render_card(c, pk, with_report=True)
        assert not rep.warnings, rep.warnings
    # le bloc est « complet » dans chaque variante : zone, police et couleur enregistrées → il se déplace et se règle comme les autres
    for v in sty.variants_of(pk, nid):
        c = sty.new_card(pk, v)
        assert c["valeurs"][f"{iid}.zone"] == [40, 500, 688, 120] and c["valeurs"][f"{iid}.police"] and c["valeurs"][f"{iid}.peinture"]["type"] == "couleur"
        assert f"{iid}.taille" in c["valeurs"] and iid in {k for k in c["etats"]}
    # texte riche (comme Ambiance / Règles)
    ir = tp.ajouter_bloc(pk, nid, "Notes du MJ", "riche")
    assert ir == "notes_du_mj" and pk.types[nid]["graphe"][ir]["noeud"] == "flux_texte"
    for v in sty.variants_of(pk, nid):
        c = sty.new_card(pk, v)
        assert c["valeurs"][f"{ir}.zone"] == [40, 400, 688, 400] and f"{ir}.texte" in c["valeurs"] and f"{ir}.police_texte" in c["valeurs"], sorted(k for k in c["valeurs"] if k.startswith(ir))
        c["valeurs"][f"{ir}.texte"] = "Des **notes** sur plusieurs lignes\nsuite"
        img, rep = render_card(c, pk, with_report=True)
        assert not rep.warnings, rep.warnings
    try:
        tp.ajouter_bloc(pk, nid, "x", "inconnu"); raise AssertionError
    except ValueError:
        pass
    tp.supprimer_bloc(pk, nid, ir)
    # réparation d'un bloc ajouté avant ce correctif (zone absente des variantes) : le modèle la réécrit
    for v in sty.variants_of(pk, nid):
        f = Path(pk.styles[v]["_chemin"]); d = json.loads(f.read_text(encoding="utf-8"))
        d["valeurs"] = {a: x for a, x in d["valeurs"].items() if not a.startswith(iid + ".")}
        f.write_text(json.dumps(d), encoding="utf-8")
    pk.reload()
    assert f"{iid}.zone" not in sty.new_card(pk, sid_t)["valeurs"]
    tp.carte_modele(pk, sid_t)
    assert sty.new_card(pk, sid_t)["valeurs"][f"{iid}.zone"] == [40, 500, 688, 120]
    assert tp.ajouter_bloc_texte(pk, nid, "Sous-titre perso") == "sous_titre_perso_2"
    try:
        tp.ajouter_bloc_texte(pk, nid, " "); raise AssertionError
    except ValueError:
        pass
    # supprimer un bloc : plus de bloc, plus de réglage dans les variantes, les cartes déjà créées se rendent encore
    vieille = sty.new_card(pk, sid_t)
    tp.supprimer_bloc(pk, nid, "sous_titre_perso_2")
    assert "sous_titre_perso_2" not in pk.types[nid]["graphe"] and "sous_titre_perso_2" not in pk.types[nid]["pile"]
    assert "sous_titre_perso" in pk.types[nid]["graphe"]
    render_card(vieille, pk)
    try:
        tp.supprimer_bloc(pk, nid, "bloc_qui_n_existe_pas"); raise AssertionError
    except ValueError:
        pass
    # le bloc ajouté et le texte par défaut voyagent dans le deck
    carte2 = sty.new_card(pk, sid_t)
    deck2 = u / "essai2.yacmdeck"
    fichiers.write_deck(deck2, {"nom": "e", "ordre": ["a"]}, {"a": carte2}, pk, embarque="minimal")
    d2 = Path(tempfile.mkdtemp())
    try:
        emb2 = Pack(fichiers.extract_pack(deck2, d2))
        assert "sous_titre_perso" in emb2.types[nid]["graphe"] and sty.new_card(emb2, sid_t)["valeurs"][titre_adr] == "TITRE DU MODÈLE"
        assert any((d2 / "images").rglob("*.png")), "images du type embarquées"
    finally:
        shutil.rmtree(d2, ignore_errors=True)

    # --- migration depuis le premier format (types/ et styles/ à plat) : identifiants conservés
    u2 = Path(tempfile.mkdtemp())
    try:
        (u2 / "types").mkdir(); (u2 / "styles").mkdir()
        ancien = json.loads((u / "types_perso" / nid / "type.json").read_text(encoding="utf-8")); ancien["id"] = "perso_ancien"
        (u2 / "types" / "perso_ancien.json").write_text(json.dumps(ancien), encoding="utf-8")
        for f in (u / "types_perso" / nid / "styles").glob("*.json"):
            s = json.loads(f.read_text(encoding="utf-8")); s["type"] = "perso_ancien"; s["id"] = "perso_ancien_" + f.stem[-6:]
            (u2 / "styles" / (s["id"] + ".json")).write_text(json.dumps(s), encoding="utf-8")
        pkm = Pack(PACK, user=u2)
        assert "perso_ancien" in pkm.types and not (u2 / "types").exists() and (u2 / "types_perso" / "perso_ancien" / "type.json").is_file()
        assert len(sty.variants_of(pkm, "perso_ancien")) == 2 and not list((u2 / "styles").glob("*.json"))
    finally:
        shutil.rmtree(u2, ignore_errors=True)

    # --- suppression : retire le type et ses styles, rien d'autre
    n = tp.supprimer(pk, nid2)
    assert n >= 3 and nid2 not in pk.types and not any(s.startswith(nid2 + "_") for s in pk.styles) and nid in pk.types and not (u / "types_perso" / nid2).exists()
    try:
        tp.supprimer(pk, "equipement"); raise AssertionError("un type du pack ne se supprime pas")
    except ValueError:
        pass
    # --- erreurs de saisie
    for mauvais in ("", "   "):
        try:
            tp.dupliquer(pk, "equipement", mauvais, "x"); raise AssertionError("nom vide accepté")
        except ValueError:
            pass
    try:
        tp.dupliquer(pk, "type_inconnu", "x", "x"); raise AssertionError
    except ValueError:
        pass
finally:
    shutil.rmtree(u, ignore_errors=True)
print("OK")
