"""Nom visible, identifiant stable et nom d'export des cartes (yacm_engine/nommage.py + Workspace)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import nommage as N, fichiers
from yacm_engine.i18n import tr as tr_

# --- moteur
i = N.nouvel_id(); assert len(i) == 6 and i.isalnum() and i == i.lower() and N.nouvel_id() != i
assert N.id_stable("a.yacmcard") == N.id_stable("a.yacmcard") != N.id_stable("b.yacmcard") and len(N.id_stable("x")) == 6
assert N.nom_export("pos_nom_id", 12, 36, "Trésor donjon", "a3f9k2") == "12_tresor_donjon_a3f9k2"
assert N.nom_export("pos_nom_id", 7, 120, "Hache", "zz") == "007_hache_zz"                  # largeur selon la taille du deck
assert N.nom_export("pos_nom", 3, 9, "Ça / va ?", "id") == "03_ca_va"
assert N.nom_export("nom_id", 3, 9, "", "abc123") == "carte_abc123" and N.nom_export("nom", 1, 1, "X", "i") == "x"
assert N.nom_export("{id}-{nom}", 1, 1, "X", "i") == "i-x"
assert N.nom_export("{pos}_{nom}", 1, 1, "x" * 99, "i") == "01_" + "x" * N.LONGUEUR_NOM
assert N.modele_valide("{pos}_{nom}") and N.modele_valide("{id}") and not N.modele_valide("{pos}") and not N.modele_valide("{truc}_{nom}") \
    and not N.modele_valide("") and not N.modele_valide(None) and not N.modele_valide("{nom")
class P:  # pack fictif
    def __init__(s, m): s.manifest = m
assert N.modele_du_pack(P({})) == "pos_nom_id" and N.modele_du_pack(P({"export": {"nommage": "nom_id"}})) == "nom_id"
assert N.modele_du_pack(P({"export": {"nommage": "{nom}_{id}_v2"}})) == "{nom}_{id}_v2" and N.modele_du_pack(P({"export": {"nommage": "{pos}"}})) == "pos_nom_id"
assert N.modele_du_pack(P({"export": {"nommage": 5}})) == "pos_nom_id"

# --- workspace
tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
assert N.modele_du_pack(ws.pack) == "pos_nom_id"
ws.open_project(ws.create_project("D1").name)
noms = {}
for k, t in enumerate(["Alpha", "Beta", "Gamma"], 1):
    c = ws.new_card("evenement_donjon"); assert len(c["id"]) == 6
    ws.set_card_title(c, t); ws.save_card(c, ws.project / f"c{k}.yacmcard")
fs = ws.card_files(); assert [f.name for f in fs] == ["c1.yacmcard", "c2.yacmcard", "c3.yacmcard"]
ordre0 = list(ws.deck()["ordre"])
ids = [ws.load_card(f)["id"] for f in fs]
assert len(set(ids)) == 3

# renommer : nom visible seul, fichier / place / identifiant intacts, annulable
assert ws.card_label(ws.load_card(fs[1])) == "Beta"
assert ws.renommer_carte(fs[1], "  Bêta   maître ") is True
assert not ws.renommer_carte(fs[1], "Bêta maître")
c = ws.load_card(fs[1]); assert c["nom"] == "Bêta maître" and ws.card_label(c) == "Bêta maître" and ws.card_title(c) == "Beta" and c["id"] == ids[1]
assert [f.name for f in ws.card_files()] == [f.name for f in fs] and ws.deck()["ordre"] == ordre0
nx = ws.noms_export(ws.card_files())
assert nx[fs[0]] == f"01_alpha_{ids[0]}" and nx[fs[1]] == f"02_beta_maitre_{ids[1]}" and nx[fs[2]] == f"03_gamma_{ids[2]}", nx
assert list(ws.noms_export(ws.card_files(), "nom").values()) == ["alpha", "beta_maitre", "gamma"]
# le rang suit la place dans le deck
ws.set_order(["c3.yacmcard", "c1.yacmcard", "c2.yacmcard"])
nx = ws.noms_export(ws.card_files()); assert nx[fs[2]].startswith("01_gamma") and nx[fs[1]].startswith("03_beta")
# nom vide = retour au titre
assert ws.renommer_carte(fs[1], "") and "nom" not in ws.load_card(fs[1]) and ws.card_label(ws.load_card(fs[1])) == "Beta"
# annulation par le journal
assert ws.renommer_carte(fs[1], "Zeta")
h = ws.card_history(fs[1])
assert h and h[0]["label"] == tr_("Renommage de la carte"), h[:2]
avant = next(v for v in h if "avant" in v["label"])
ws.restore_card_version(fs[1], avant["id"])
assert "nom" not in ws.load_card(fs[1]) and ws.deck()["ordre"][:3] == ["c3.yacmcard", "c1.yacmcard", "c2.yacmcard"]       # annulé, place conservée

# carte sans id (ancienne) : repli stable, identique à chaque lecture
raw = fichiers.read(fs[0]); raw["carte"].pop("id", None)
fichiers.write_card(fs[0], raw["carte"], ws.pack, "aucun")
a, b = ws.load_card(fs[0])["id"], ws.load_card(fs[0])["id"]
assert a == b == N.id_stable("c1.yacmcard")
ws.save_card(ws.load_card(fs[0]), fs[0]); assert fichiers.read(fs[0])["carte"]["id"] == a        # enregistré à la sauvegarde

# copie : nouvel identifiant
cp = ws.copie_de(ws.load_card(fs[2])); assert cp["id"] != ws.load_card(fs[2])["id"]

# modèle libre du pack
ws.pack.manifest.setdefault("export", {})["nommage"] = "{nom}_{id}_v2"
assert N.modele_du_pack(ws.pack) == "{nom}_{id}_v2" and ws.noms_export(ws.card_files())[fs[0]].endswith("_v2")
print("test_nommage OK")
