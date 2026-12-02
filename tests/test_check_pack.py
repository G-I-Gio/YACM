"""check_pack : chaque règle se déclenche sur un défaut précis, et le pack Warhammer Quest (et son pack de preuve) reste propre."""
import copy, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine.pack import Pack
from yacm_engine.check import check_pack

u = Path(tempfile.mkdtemp())
try:
    pk = Pack(ROOT / "PACKS" / "warhammer_quest", user=u)
    assert check_pack(pk) == [], check_pack(pk)
    for proof in (ROOT / "exemples").glob("*/pack.json"):
        assert check_pack(Pack(proof.parent, user=u)) == [], proof

    def avec(mutation, attendu):
        """Applique `mutation(pack)` sur une copie en mémoire, vérifie qu'un message contient `attendu`, puis restaure."""
        sauve = (copy.deepcopy(pk.manifest), copy.deepcopy(pk.types), copy.deepcopy(pk.styles))
        try:
            mutation(pk)
            msgs = check_pack(pk)
            assert any(attendu in m for m in msgs), (attendu, msgs)
        finally:
            pk.manifest, pk.types, pk.styles = sauve

    g = lambda p: p.types["tresor"]["graphe"]
    tid = next(t for t in pk.types if len(pk.types[t]["graphe"]) > 3 and "titre" in pk.types[t]["graphe"])
    gt = lambda p: p.types[tid]["graphe"]
    sid = next(s for s, st in pk.styles.items() if st.get("variante") and st.get("type") == tid)

    # --- pack, nœuds, générateurs
    avec(lambda p: p.manifest.pop("version"), "« version » manquant")
    avec(lambda p: p.manifest.update(format=[0, 5]), "« format » doit être")
    nd = next(iter(pk.nodes.values()))
    nd.entrees["zz"] = {"type": "BIDON"}
    assert any("type inconnu 'BIDON'" in m for m in check_pack(pk))
    del nd.entrees["zz"]
    avec(lambda p: p.manifest.update(generateurs={"g": {"type": "inexistant"}}), "générateur g invalide")
    avec(lambda p: p.manifest.update(generateurs={"g": {"type": "entiers", "min": "x"}}), "générateur g invalide")
    # --- types
    avec(lambda p: p.types[tid].pop("nom"), "« nom » obligatoire")
    avec(lambda p: p.types[tid].update(graphe={}), "« graphe » absent ou vide")
    avec(lambda p: p.types[tid].update(pile=list(p.types[tid]["graphe"]) + ["fantome"]), "« pile » cite l'instance inconnue 'fantome'")
    avec(lambda p: p.types[tid].update(serie={"lignes": [{"valeurs": 1}]}), "« serie » doit contenir « variables »")
    avec(lambda p: p.types[tid].update(serie={"variables": [{"id": "v"}]}), "« id » et « adresse » obligatoires")
    avec(lambda p: p.types[tid].update(serie={"variables": [{"id": "v", "adresse": "nul.part"}]}), "vise une instance absente du graphe")
    avec(lambda p: p.types[tid].update(serie={"variables": [{"id": "v", "adresse": "titre.texte", "generateur": "zz"}]}), "générateur inconnu 'zz'")
    # --- instances et liens
    avec(lambda p: gt(p)["titre"].update(noeud="nœud_bidon"), "nœud inconnu 'nœud_bidon'")
    avec(lambda p: gt(p)["titre"].setdefault("entrees", {}).update(entree_bidon=1), "entrée inconnue 'entree_bidon'")
    avec(lambda p: gt(p)["titre"].setdefault("entrees", {}).update(texte={"lien": ["absent", "texte"]}), "lien vers l'instance inconnue 'absent'")
    avec(lambda p: gt(p)["titre"].setdefault("entrees", {}).update(texte={"lien": ["fond", "inexistante"]}), "n'a pas de sortie 'inexistante'")
    avec(lambda p: gt(p)["titre"].setdefault("entrees", {}).update(police="$jeton_bidon"), "jeton inconnu '$jeton_bidon'")
    avec(lambda p: gt(p)["titre"].update(etat="peut-être"), "état invalide 'peut-être'")
    avec(lambda p: gt(p)["titre"].update(etats={"sous": "oui"}), "élément 'sous' inconnu")
    # --- styles : portée, valeurs, états, images, objets
    avec(lambda p: p.styles[sid].pop("nom"), f"Style {sid} : « nom » obligatoire")
    avec(lambda p: p.styles[sid].update(type="type_bidon"), "variante d'un type inconnu")
    avec(lambda p: p.styles[sid].update(variante_de="autre"), "ne peut pas dépendre d'une autre variante")
    avec(lambda p: p.styles[sid].update(variante=False, variante_de="introuvable"), "ne désigne pas une variante")
    avec(lambda p: p.styles[sid].update(variante=False, type="type_bidon"), "type inconnu 'type_bidon'")
    avec(lambda p: p.styles[sid]["valeurs"].update({"titre.taile_max": 50}), "'titre.taile_max' vise une entrée inconnue")
    avec(lambda p: p.styles[sid]["valeurs"].update({"fantome.texte": "x"}), "'fantome.texte' vise une instance absente")
    avec(lambda p: p.styles[sid]["valeurs"].update({"fond.fond": {"type": "image", "fichier": "FONDS/absent.png"}}), "image introuvable 'FONDS/absent.png' pour 'fond.fond'")
    avec(lambda p: p.styles[sid].update(etats={"fantome": "oui"}), "l'état 'fantome' vise un élément absent")
    avec(lambda p: p.styles[sid].update(etats={"titre": "bof"}), "état invalide 'bof'")
    avec(lambda p: p.styles[sid].update(objets=[{"fichier": "X/absent.png"}]), "image introuvable 'X/absent.png' (objet libre)")
    avec(lambda p: [p.styles.pop(s) for s in [s for s, st in p.styles.items() if st.get("type") == tid]], f"Type {tid} : aucune variante")
    # --- un style de portée « pack » n'est pas contrôlé contre un type
    pk.styles["__pack"] = {"id": "__pack", "nom": "Global", "valeurs": {"x.y": 1}}
    assert check_pack(pk) == []
    del pk.styles["__pack"]
    print("OK test_check_pack")
finally:
    shutil.rmtree(u, ignore_errors=True)
