"""Séries de cartes : lignes (« Partie unique / Partie n »), noms de fichiers du script GIMP, modification d'une carte (toutes / seule),
réalignement, cartes orphelines (conserver / regénérer)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import render_card
from yacm_engine.series import SerieError

ws = Workspace(user=Path(tempfile.mkdtemp()))
ws.create_project("Dos"); ws.open_project("dos")
m = ws.new_card("dos_valeur_catacombes")
assert ws.serie_def("dos_valeur") and ws.serie_def("dos_simple") is None
lg = ws.serie_lignes_defaut("dos_valeur")
assert [r["nom"] for r in lg] == ["Partie unique", "Partie 1", "Partie 2", "Partie 3"] and ws.serie_ligne_nouvelle("dos_valeur", 4)["valeurs"] == {"partie": "PARTIE 4"}

# le jeu d'exemples du script GIMP (62 PNG) : D (partie unique), parties 1, 2 et 3
U = "D11;D12;D14;D15;D16;D22;D24;D25;D26;D31;D35;D36;D43;D44;D45;D46;D51;D65;D66"
P12 = "D13;D21;D23;D32;D33;D34;D41;D42;D52;D53;D54;D55;D56;D61;D62;D63;D64"
P3 = "D32;D33;D52;D53;D54;D55;D56;D61;D62"
lg[0]["valeurs"]["valeur"] = U; lg[1]["valeurs"]["valeur"] = P12; lg[2]["valeurs"]["valeur"] = P12; lg[3]["valeurs"]["valeur"] = P3
plan = ws.plan_series("dos_valeur", None, lg)
names = sorted(x["fichier"] for x in plan["cartes"])
assert len(names) == 62 and names[0] == "D11" and "D34_PART_1" in names and "D62_PART_3" in names and "D13_PART_3" not in names, names
for fn in ("D11", "D13_PART_1", "D13_PART_2", "D32_PART_3", "D66"):
    assert fn in names
# saisies : plages, listes avec espaces, parties vides ignorées, erreurs
lg2 = ws.serie_lignes_defaut("dos_valeur")
assert len(ws.plan_series("dos_valeur", None, lg2)["cartes"]) == 36                    # D11-D66 par défaut, parties vides ignorées
lg2[0]["valeurs"]["valeur"] = "D11; D13; D66"
assert [x["fichier"] for x in ws.plan_series("dos_valeur", None, lg2)["cartes"]] == ["D11", "D13", "D66"]
lg2[0]["valeurs"]["valeur"] = "D77"
try:
    ws.plan_series("dos_valeur", None, lg2); raise SystemExit("saisie invalide acceptée")
except SerieError:
    pass

# génération dans le deck
r = ws.generate_series(m, lg, "Dos bestiaire"); sid = r["serie"]
assert r["creees"] == 62 and len(ws.card_files()) == 62
files = {f.stem: f for f in ws.card_files()}
c = ws.load_card(files["d34_partie_1"])
assert c["valeurs"]["valeur.texte"] == "D34" and c["valeurs"]["partie.texte"] == "PARTIE 1" and c["valeurs"]["partie.actif"] is True
c0 = ws.load_card(files["d11"]); assert c0["valeurs"]["partie.actif"] is False and c0["serie"]["fichier"] == "D11"
render_card(c, ws.pack)
assert ws.deck()["series"][sid]["modele"]["type"] == "dos_valeur" and "valeur.texte" not in ws.deck()["series"][sid]["modele"]["valeurs"]

# modification d'une carte : « cette carte uniquement » puis « toutes les cartes »
old = ws.load_card(files["d11"]); new = ws.load_card(files["d11"])
new["valeurs"]["niveau.texte"] = "NIVEAU 9"; new["valeurs"]["valeur.texte"] = "D11 bis"        # le D reste propre à la carte
ch = ws.series_changes(old, new); assert ch == ["valeurs:niveau.texte"], ch
assert ws.save_series_edit(new, files["d11"], ch, "seule") == 0
assert ws.load_card(files["d12"])["valeurs"]["niveau.texte"] == "NIVEAU 1" and ws.load_card(files["d11"])["serie"]["ecarts"] == ch
old = ws.load_card(files["d12"]); new = ws.load_card(files["d12"]); new["valeurs"]["niveau.texte"] = "NIVEAU 5"; new["valeurs"]["titre.texte"] = "AUTRE"
ch = ws.series_changes(old, new); assert set(ch) == {"valeurs:niveau.texte", "valeurs:titre.texte"}
assert ws.save_series_edit(new, files["d12"], ch, "toutes") == 61
assert ws.load_card(files["d34_partie_2"])["valeurs"]["titre.texte"] == "AUTRE" and ws.load_card(files["d34_partie_2"])["valeurs"]["niveau.texte"] == "NIVEAU 5"
cc = ws.load_card(files["d11"])
assert cc["valeurs"]["niveau.texte"] == "NIVEAU 9" and cc["valeurs"]["titre.texte"] == "AUTRE", "le réglage propre à la carte est protégé"
assert ws.deck()["series"][sid]["modele"]["valeurs"]["titre.texte"] == "AUTRE"
assert ws.load_card(files["d34_partie_2"])["valeurs"]["partie.texte"] == "PARTIE 2"
# réalignement
ra = ws.realign_series_card(cc); assert ra["valeurs"]["niveau.texte"] == "NIVEAU 5" and ra["serie"]["ecarts"] == [] and ra["valeurs"]["valeur.texte"] == "D11"

# régénération : D63 et D64 retirés des parties 1 et 2 ; conserver puis regénérer
lg3 = ws.deck()["series"][sid]["lignes"]
for i in (1, 2):
    lg3[i]["valeurs"]["valeur"] = lg3[i]["valeurs"]["valeur"].replace(";D63;D64", "")
pl = ws.plan_series("dos_valeur", sid, lg3); assert len(pl["orphelines"]) == 4 and all(x["existe"] for x in pl["cartes"])
r = ws.generate_series(ws.load_card(files["d12"]), lg3, orphelines="conserver"); assert r["conservees"] == 4 and len(ws.card_files()) == 62
assert "serie" not in ws.load_card(files["d63_partie_1"])
lg3[0]["valeurs"]["valeur"] = U.replace("D11;", "")
r = ws.generate_series(ws.load_card(files["d12"]), lg3, orphelines="regenerer"); assert r["supprimees"] == 1 and not files["d11"].exists()
print("OK")
