"""Diagnostic, lot 2 : commandes externes (liste fixe, consentement), « sans objet », cœurs Windows, noms de cartes graphiques, mesure et export."""
import json
import os
import re
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from yacm_app.diagnostic import analyse, bench, collecte, consentement, export, rapport, schema
from yacm_app.diagnostic import commandes as C
from yacm_engine import i18n

i18n.setup([ROOT / "DATA" / "LANG"], "fr")

# ------------------------------------------------------------------------------------------------ liste fixe de commandes
assert [c.id for c in C.applicables("linux")] == ["lspci"] and [c.id for c in C.applicables("win32")] == ["powercfg"] and C.applicables("darwin") == []
for c in C.COMMANDES:
    assert isinstance(c.args, tuple) and c.delai_s <= 10 and "shell" not in c.ligne and not re.search(r"[|;&<>$`]", c.ligne), c
e1 = C.empreinte(C.applicables("linux"))
assert e1 == C.empreinte(C.applicables("linux")) and e1 != C.empreinte(C.applicables("win32"))
assert C.empreinte([C.Commande("lspci", "lspci", ("-mm", "-nn", "-v"), "linux", "x")]) != e1                   # un paramètre change : l'empreinte aussi

# refus : rien n'est lancé
r = C.executer(False, "linux")
assert r == [{"id": "lspci", "ligne": "lspci -mm -nn", "etat": "refusee", "duree_ms": 0, "sortie": ""}]
# programme absent : pas d'exception
absent = C.Commande("x", "programme-qui-n-existe-pas", (), "linux", "x")
assert C.lancer(absent)["etat"] == "absente"
# un programme réel (python) : lancée, sortie lue ; délai dépassé : échec sans exception
ok = C.lancer(C.Commande("py", Path(sys.executable).name if C.shutil.which(Path(sys.executable).name) else "python3", ("-c", "print('bonjour')"), "linux", "x"))
assert ok["etat"] == "lancee" and "bonjour" in ok["sortie"], ok
lent = C.lancer(C.Commande("py", "python3", ("-c", "import time; time.sleep(5)"), "linux", "x", 0.3))
assert lent["etat"] == "echec", lent

# ------------------------------------------------------------------------------------------------ consentement
class FauxWs:
    def __init__(self): self.cfg = {}
    def config(self): return dict(self.cfg)
    def set_config(self, k, v): self.cfg[k] = v

appels = []
def demander(choix, retenir):
    def f(prevues):
        appels.append([c.id for c in prevues])
        return choix, retenir
    return f
consentement.oublier_session()
ws = FauxWs()
assert consentement.obtenir(ws, demander("autorise", False), "linux") == "autorise" and len(appels) == 1
assert consentement.obtenir(ws, demander("refuse", False), "linux") == "autorise" and len(appels) == 1          # une fois par session
assert consentement.CLE_CONFIG not in ws.cfg                                                  # pas coché : rien de mémorisé
consentement.oublier_session()
assert consentement.obtenir(ws, demander("refuse", True), "linux") == "refuse" and ws.cfg[consentement.CLE_CONFIG]["choix"] == "refuse"
consentement.oublier_session()
n = len(appels)
assert consentement.obtenir(ws, demander("autorise", False), "linux") == "refuse" and len(appels) == n           # mémorisé : on ne redemande pas
consentement.oublier_session()
ws.cfg[consentement.CLE_CONFIG]["empreinte"] = "ancienne"                                                       # liste modifiée : on redemande
assert consentement.obtenir(ws, demander("autorise", False), "linux") == "autorise" and len(appels) == n + 1
consentement.oublier_session()
assert consentement.obtenir(FauxWs(), demander("annule", True), "linux") == "annule" and consentement.choix_session() is None   # annuler n'est jamais retenu
assert consentement.obtenir(FauxWs(), demander("annule", True), "darwin") == "autorise"                           # rien à demander sur ce système
consentement.oublier_session()

# ------------------------------------------------------------------------------------------------ analyses
lspci = '''00:02.0 "VGA compatible controller [0300]" "Intel Corporation [8086]" "Raptor Lake-S GT1 [UHD Graphics 770] [a780]" -r04 "ASRock Incorporation [1849]" "Device [a780]"
03:00.0 "VGA compatible controller [0300]" "Advanced Micro Devices, Inc. [AMD/ATI] [1002]" "Navi 21 [Radeon RX 6800/6800 XT / 6900 XT] [73bf]" -rc1 "Sapphire [1da2]" "Device [e438]"
04:00.0 "Ethernet controller [0200]" "Realtek [10ec]" "RTL8125 [8125]" -r05
'''
t = analyse.lspci_gpus(lspci)
assert t[(0x1002, 0x73bf)][1] == "Navi 21 [Radeon RX 6800/6800 XT / 6900 XT]" and (0x10ec, 0x8125) not in t and len(t) == 2, t
cartes = [{"nom": "PCI 1002:73bf", "fournisseur": None}, {"nom": "Autre carte"}, {"nom": "PCI ffff:0001"}]
analyse.appliquer_noms_gpu(cartes, t)
assert cartes[0]["nom"].startswith("Navi 21") and cartes[0]["fournisseur"].startswith("Advanced Micro") and cartes[1]["nom"] == "Autre carte" and cartes[2]["nom"] == "PCI ffff:0001"
assert analyse.nom_plan_powercfg("GUID du modèle de gestion de l'alimentation : 381b4222-f694-41f0-9685-ff5bb260df2e  (Équilibré)\n") == "Équilibré"
assert analyse.nom_plan_powercfg("") is None and analyse.nom_plan_powercfg("sans parenthèses") is None

def enreg(relation, taille=48): return struct.pack("<II", relation, taille) + b"\0" * (taille - 8)
assert analyse.compter_coeurs(enreg(0) * 8) == 8 and analyse.compter_coeurs(enreg(0, 64) + enreg(1) + enreg(0, 64)) == 2
assert analyse.compter_coeurs(b"") is None and analyse.compter_coeurs(struct.pack("<II", 0, 0)) is None                   # taille nulle : pas de boucle infinie

# ------------------------------------------------------------------------------------------------ « sans objet » et résultats des commandes dans le rapport
assert "cpu.gouverneur" in schema.sans_objet("win32") and "cpu.gouverneur" not in schema.sans_objet("linux")
assert "processus.mode_efficacite" in schema.sans_objet("linux") and schema.sans_objet("darwin") == set()
plat = {"gpu.cartes": [{"nom": "PCI 1002:73bf"}]}
collecte._appliquer_commandes(plat, [{"id": "lspci", "ligne": "lspci -mm -nn", "etat": "lancee", "duree_ms": 12, "sortie": lspci},
                                     {"id": "powercfg", "ligne": "powercfg.exe /getactivescheme", "etat": "refusee", "duree_ms": 0, "sortie": ""}])
assert plat["gpu.cartes"][0]["nom"].startswith("Navi 21") and "alimentation.plan_nom" not in plat
assert plat["consentement.commandes"][0] == {"id": "lspci", "ligne": "lspci -mm -nn", "etat": "lancee", "duree_ms": 12} and "sortie" not in plat["consentement.commandes"][0]

donnees = schema.remplir(schema.vide(), plat | {"performances.rendu_carte_ms": 41.5})
for code, attendus in (("fr", ("lspci -mm -nn · lancée · 12 ms", "refusée", "non mesuré", "41.5")), ("en", ("launched", "refused", "not measured")), ("es", ("lanzada", "rechazada", "no medido"))):
    i18n.setup([ROOT / "DATA" / "LANG"], code)
    texte = rapport.en_texte(donnees)
    assert all(a in texte for a in attendus), (code, [a for a in attendus if a not in texte])
i18n.setup([ROOT / "DATA" / "LANG"], "fr")
sans = rapport.en_texte(donnees).splitlines()
ligne = next(l for l in sans if "(cpu.gouverneur)" in l)
assert ("sans objet" in ligne) == (sys.platform == "win32") and ("indisponible" in ligne) == (sys.platform != "win32"), ligne
assert "sans_objet" in json.loads(rapport.en_json(donnees)) and "cpu.gouverneur" in json.loads(rapport.en_json(donnees))["sans_objet"] or sys.platform != "win32"

# ------------------------------------------------------------------------------------------------ mesure (gestes factices)
compte = {"r": 0, "d": 0}
def rendre(): compte["r"] += 1
def dessiner(): compte["d"] += 1
m = bench.mesurer(rendre, dessiner, "1920×1080", essais_max=6, duree_max_s=2)
assert compte == {"r": 6, "d": 6} and m["performances.rendu_carte_essais"] == 6 and m["performances.dessin_zone"] == "1920×1080"
assert set(m) == {"performances." + c for c, _ in schema.CHAMPS["performances"]}, set(m)
assert m["performances.rendu_carte_max_ms"] >= m["performances.rendu_carte_ms"] >= 0
vus = []
bench.mesurer(rendre, dessiner, None, essais_max=10, duree_max_s=2, progression=lambda f: (vus.append(f), len(vus) < 3)[1])       # annulation : s'arrête vite
assert len(vus) == 3 and vus == sorted(vus) and vus[-1] <= 1.0
interrompu = bench.mesurer(lambda: None, lambda: None, None, essais_max=0)
assert interrompu["performances.rendu_carte_ms"] is None                                                      # rien mesuré : « non mesuré », pas d'erreur

# ------------------------------------------------------------------------------------------------ export
tmp = Path(tempfile.mkdtemp())
journal = tmp / "debug.log"
journal.write_text("\n".join(f"ligne {i} {os.path.expanduser('~')}" for i in range(6000)), encoding="utf-8")
fin = export.fin_du_journal(journal, 100)
assert fin.count("\n") == 100 and fin.splitlines()[-1].startswith("ligne 5999") and export.fin_du_journal(tmp / "absent.log") is None and export.fin_du_journal(None) is None
fichiers = export.contenu(donnees, fin, "2026-12-13 12:00:00")
assert set(fichiers) == {"rapport.txt", "rapport.json", "journal.txt"} and set(export.contenu(donnees, None)) == {"rapport.txt", "rapport.json"}
home = os.path.expanduser("~")
if len(home) > 3 and home not in ("/", "/root"):
    assert home not in fichiers["journal.txt"]
archive = tmp / export.nom_par_defaut()
assert re.fullmatch(r"diagnostic_\d{8}-\d{4}\.zip", archive.name)
export.ecrire_archive(archive, fichiers)
with zipfile.ZipFile(archive) as z:
    assert sorted(z.namelist()) == ["journal.txt", "rapport.json", "rapport.txt"] and json.loads(z.read("rapport.json"))["format"] == rapport.FORMAT
    assert z.read("rapport.txt").decode("utf-8").startswith("=====")
assert sorted(p.name for p in tmp.iterdir()) == sorted([archive.name, "debug.log"])                          # rien d'autre n'est écrit à côté
print("OK test_diagnostic_lot2")

# « non demandé » (commande refusée) et pas de charge sans batterie
d2 = schema.remplir(schema.vide(), {"consentement.commandes": [{"id": "powercfg", "ligne": "x", "etat": "refusee", "duree_ms": 0}], "alimentation.batterie_presente": False})
assert schema.non_demandees(d2) == {"alimentation.plan_nom"} and "alimentation.charge_pct" in schema.sans_objet("win32", d2)
i18n.setup([ROOT / "DATA" / "LANG"], "fr")
vraie = rapport.sys.platform
rapport.sys.platform = "win32"                                    # simule Windows pour ce texte
try:
    tx = rapport.en_texte(d2)
finally:
    rapport.sys.platform = vraie
assert next(l for l in tx.splitlines() if "(alimentation.plan_nom)" in l).endswith("non demandé")
assert next(l for l in tx.splitlines() if "(alimentation.charge_pct)" in l).endswith("sans objet")
assert schema.non_demandees(schema.remplir(schema.vide(), {})) == set()
print("OK lot2 bis")
