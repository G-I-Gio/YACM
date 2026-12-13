"""Diagnostic (lot 1) : analyseurs purs sur des exemples enregistrés (Windows et Linux), schéma complet sur tout système, collecte Linux sur une arborescence
/proc /sys simulée, rapport JSON et texte (FR / EN / ES, mêmes clés), masquage, principe « lecture seule », niveau de debug « diagnostic »."""
import json, os, re, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from yacm_app.diagnostic import analyse as A, schema

# ---------------------------------------------------------------------------------------------------- analyseurs (aucun système requis)
assert A.os_release('NAME="Debian"\nPRETTY_NAME="Debian GNU/Linux 13 (trixie)"\n') == "Debian GNU/Linux 13 (trixie)"
assert A.os_release("") is None
CPUINFO = "processor\t: 0\nmodel name\t: AMD Ryzen 7 7700X 8-Core Processor\nphysical id\t: 0\ncpu cores\t: 8\n\nprocessor\t: 1\nmodel name\t: AMD Ryzen 7 7700X 8-Core Processor\nphysical id\t: 0\ncpu cores\t: 8\n"
c = A.cpuinfo(CPUINFO)
assert c == {"cpu.nom": "AMD Ryzen 7 7700X 8-Core Processor", "cpu.threads": 2, "cpu.coeurs": 8}, c
assert A.cpuinfo("")["cpu.nom"] is None
assert A.meminfo("MemTotal:       32768000 kB\nMemFree: 1 kB\nMemAvailable:   16384000 kB\n") == {"memoire.totale_mo": 32000, "memoire.disponible_mo": 16000}
assert A.meminfo("n'importe quoi") == {"memoire.totale_mo": None, "memoire.disponible_mo": None}
s = A.statut_proc("Name:\tpython\nVmHWM:\t  204800 kB\nVmRSS:\t  102400 kB\nThreads:\t7\n")
assert s == {"processus.memoire_mo": 100, "processus.memoire_pic_mo": 200, "processus.threads": 7}, s
MAPS = ("7f00-7f10 r-xp 00000000 08:01 1 /usr/lib/x86_64-linux-gnu/libc.so.6\n7f10-7f20 r--p 0 08:01 1 /usr/lib/x86_64-linux-gnu/libc.so.6\n"
        "7f20-7f30 r-xp 0 08:01 2 /opt/obs/lib/obs-vkcapture.so\n7f30-7f40 rw-p 0 00:00 0\n7f40-7f50 r-xp 0 08:01 3 /tmp/x y/données.so (deleted)\n")
mods = A.maps_modules(MAPS)
assert mods == ["/usr/lib/x86_64-linux-gnu/libc.so.6", "/opt/obs/lib/obs-vkcapture.so", "/tmp/x y/données.so"], mods
assert A.modules_etrangers(mods, ["/usr/lib", "/tmp/"]) == ["/opt/obs/lib/obs-vkcapture.so"]
assert A.modules_etrangers([r"C:\Windows\System32\kernel32.dll", r"D:\Autre\graphics-hook64.dll", r"C:\Python313\python313.dll"], [r"C:\Windows", r"C:\Python313"]) == [r"D:\Autre\graphics-hook64.dll"]
g = A.pci_gpu("0x1002", "0x73bf", "amdgpu", "6.1")
assert g["nom"] == "PCI 1002:73bf" and g["fournisseur"] == "AMD" and g["pilote"] == "amdgpu" and g["pilote_version"] == "6.1", g
assert A.pci_gpu(None, None, None)["nom"] is None
g = A.gpu_registre({"DriverDesc": "AMD Radeon RX 6800", "DriverVersion": "31.0.21924.61", "DriverDate": "9-9-2024", "ProviderName": "Advanced Micro Devices, Inc.",
                    "HardwareInformation.qwMemorySize": 16 * 1024 ** 3})
assert g["nom"] == "AMD Radeon RX 6800" and g["pilote_version"] == "31.0.21924.61" and g["memoire_mo"] == 16384, g
assert A.gpu_registre({"DriverDesc": None}) is None and A.gpu_registre({}) is None
assert A.gpu_registre({"DriverDesc": "X", "HardwareInformation.qwMemorySize": (2 * 1024 ** 3).to_bytes(8, "little")})["memoire_mo"] == 2048
assert [A.preference_gpu(v) for v in ("GpuPreference=2;", "GpuPreference=1;", "GpuPreference=0;", "", None)] == ["performances", "economie", "systeme", "systeme", None]
assert A.guid_plan("{381B4222-F694-41F0-9685-FF5BB260DF2E}") == "equilibre" and A.guid_plan("a1841308-3541-4fab-bc81-f71556f20b4a") == "economie" and A.guid_plan("x") is None
assert A.guid_mode("961cc777-2547-4f9d-8174-7d86181b8a7a") == "economie" and A.guid_mode("00000000-0000-0000-0000-000000000000") == "equilibre"
assert A.nom_windows("Windows 10 Pro", "26100", "24H2") == "Windows 11 Pro 24H2" and A.nom_windows("Windows 10 Pro", "19045", "22H2") == "Windows 10 Pro 22H2"
assert A.nom_windows(None, "1", "1") is None
b = A.batterie_linux([{"type": "Battery", "status": "Discharging", "capacity": "87"}, {"type": "Mains", "online": "0"}])
assert b == {"alimentation.source": "batterie", "alimentation.charge_pct": 87, "alimentation.batterie_presente": True}, b
assert A.batterie_linux([{"type": "Mains", "online": "1"}])["alimentation.source"] == "secteur"
assert A.batterie_linux([])["alimentation.source"] is None
# bridage : un constat, avec ses raisons ; « inconnu » quand rien n'est connu
assert A.bridage({}) == {"valeur": "inconnu", "raisons": []}
assert A.bridage({"alimentation.source": "secteur"}) == {"valeur": "non", "raisons": []}
assert A.bridage({"alimentation.source": "batterie", "alimentation.economiseur": True, "processus.mode_efficacite": "force", "cpu.gouverneur": "powersave",
                  "alimentation.plan": "economie", "alimentation.mode": "economie"})["raisons"] == ["batterie", "economiseur", "plan_economie", "mode_economie", "processus_bride", "gouverneur_powersave"]
assert A.bridage({"processus.mode_efficacite": "automatique"})["valeur"] == "non"

# ---------------------------------------------------------------------------------------------------- schéma
vide = schema.vide()
assert set(vide) == {s for s, _ in schema.SECTIONS} and all(v is None for sec in vide.values() for v in sec.values())
assert len(schema.cles()) == len(set(schema.cles())) and "alimentation.bridage" in schema.cles() and all(c.startswith("gpu.") for c in schema.cles("gpu"))
r = schema.remplir(schema.vide(), {"cpu.nom": "X", "inconnue.cle": 1, "cpu.inexistant": 2})
assert r["cpu"]["nom"] == "X" and "inexistant" not in r["cpu"] and "inconnue" not in r
for cle, table in schema.VALEURS.items():
    assert cle in schema.cles(), cle                                      # chaque table de valeurs désigne une vraie clé

# ---------------------------------------------------------------------------------------------------- masquage
from yacm_app.diagnostic import rapport as R
m = R.masquer({"chemin": "C:\\Users\\Giovany\\Docs\\a.png", "autre": ["/home/giovany/x", "MACHINE-42 et giovany"], "n": 3},
              domicile="C:\\Users\\Giovany", utilisateur="Giovany", machine="MACHINE-42")
assert "Giovany" not in json.dumps(m) and "giovany" not in json.dumps(m).lower() and "MACHINE-42" not in json.dumps(m) and m["n"] == 3, m
assert "<machine>" in m["autre"][1] and "<utilisateur>" in m["autre"][1]
assert R.masquer("ab", utilisateur="ab") == "ab"                         # nom trop court : pas de remplacement qui abîmerait le texte

# ---------------------------------------------------------------------------------------------------- principe « lecture seule »
interdits = re.compile(r"subprocess|os\.system|Popen|SetValue|DeleteKey|CreateKey|SetProcessInformation|SetPriorityClass|SetThreadExecutionState|\.write_text|\.write_bytes|os\.remove|unlink|shutil|open\([^)]*[\"']w")
for f in sorted((ROOT / "yacm_app" / "diagnostic").glob("*.py")):
    texte = "\n".join(l for l in f.read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith(("#", '"""')))
    if f.name == "commandes.py":                                           # le seul fichier qui lance des programmes (liste fixe, voir test_diagnostic_lot2)
        texte = re.sub(r"subprocess|shutil", "", texte)
    trouve = interdits.findall(texte)
    assert not trouve, f"{f.name} : appel qui modifie le système ou lance un programme : {trouve}"

# ---------------------------------------------------------------------------------------------------- collecte Linux sur une arborescence simulée
from yacm_app.diagnostic import collecte_linux as L
tmp = Path(tempfile.mkdtemp())
def ecrire(rel, contenu):
    p = tmp / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(contenu, encoding="utf-8")
ecrire("etc/os-release", 'PRETTY_NAME="Test Linux 1"\n')
ecrire("proc/cpuinfo", CPUINFO)
ecrire("proc/meminfo", "MemTotal: 2097152 kB\nMemAvailable: 1048576 kB\n")
ecrire("proc/self/status", "VmRSS: 51200 kB\nVmHWM: 61440 kB\nThreads: 4\n")
ecrire("proc/self/maps", MAPS)
ecrire("sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq", "2400000\n")
ecrire("sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq", "4500000\n")
ecrire("sys/devices/system/cpu/cpu0/cpufreq/scaling_governor", "powersave\n")
ecrire("sys/class/drm/card0/device/vendor", "0x1002\n")
ecrire("sys/class/drm/card0/device/device", "0x73bf\n")
ecrire("sys/class/drm/card0-DP-1/status", "connected\n")                 # connecteur : ignoré
ecrire("sys/class/power_supply/BAT0/type", "Battery\n")
ecrire("sys/class/power_supply/BAT0/status", "Discharging\n")
ecrire("sys/class/power_supply/BAT0/capacity", "64\n")
ecrire("sys/class/power_supply/AC/type", "Mains\n")
ecrire("sys/class/power_supply/AC/online", "0\n")
L.RACINE = tmp
plat = {}
for f in L.COLLECTEURS:
    plat.update(f())
assert plat["systeme.os"] == "Test Linux 1" and plat["cpu.nom"].startswith("AMD Ryzen") and plat["cpu.gouverneur"] == "powersave"
assert plat["cpu.frequence_mhz"] == 2400 and plat["cpu.frequence_max_mhz"] == 4500 and plat["memoire.totale_mo"] == 2048 and plat["memoire.disponible_mo"] == 1024
assert plat["alimentation.source"] == "batterie" and plat["alimentation.charge_pct"] == 64 and plat["alimentation.batterie_presente"] is True
assert [g["nom"] for g in plat["gpu.cartes"]] == ["PCI 1002:73bf"], plat["gpu.cartes"]
assert plat["processus.memoire_mo"] == 50 and plat["processus.threads"] == 4 and len(plat["_modules"]) == 3
# racine absente : tout est « indisponible », aucune exception
L.RACINE = tmp / "n_existe_pas"
vides = {}
for f in L.COLLECTEURS:
    vides.update(f())
assert vides["cpu.nom"] is None and vides["gpu.cartes"] == [] and vides["alimentation.source"] is None

# ---------------------------------------------------------------------------------------------------- lectures du registre Windows (module `winreg` simulé)
import types
CLE_NT = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
CLASSE = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
ARBRE = {
    ("HKLM", CLE_NT): {"values": {"ProductName": "Windows 10 Pro", "CurrentBuild": "26100", "UBR": 2605, "DisplayVersion": "24H2"}},
    ("HKLM", r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"): {"values": {"ProcessorNameString": "AMD Ryzen 7 7700X 8-Core Processor   ", "~MHz": 4500}},
    ("HKLM", CLASSE): {"values": {}, "subkeys": ["0000", "0001", "Configuration", "Properties"]},
    ("HKLM", CLASSE + r"\0000"): {"values": {"DriverDesc": "AMD Radeon RX 6800", "DriverVersion": "32.0.21025.10016", "DriverDate": "9-3-2025", "ProviderName": "Advanced Micro Devices, Inc.",
                                             "HardwareInformation.qwMemorySize": 16 * 1024 ** 3}},
    ("HKLM", CLASSE + r"\0001"): {"values": {"DriverDesc": "AMD Radeon(TM) Graphics", "DriverVersion": "32.0.1", "ProviderName": "AMD"}},
    ("HKCU", r"Software\Microsoft\DirectX\UserGpuPreferences"): {"values": {sys.executable: "GpuPreference=2;", r"C:\autre.exe": "GpuPreference=1;"}},
}
class _Cle:
    def __init__(self, noeud): self.noeud = noeud
    def __enter__(self): return self
    def __exit__(self, *a): return False
def _ouvrir(racine, chemin):
    if (racine, chemin) not in ARBRE:
        raise FileNotFoundError(chemin)
    return _Cle(ARBRE[(racine, chemin)])
def _valeur(cle, nom):
    if nom not in cle.noeud["values"]:
        raise FileNotFoundError(nom)
    return (cle.noeud["values"][nom], 1)
def _sous(cle, i):
    try:
        return cle.noeud.get("subkeys", [])[i]
    except IndexError:
        raise OSError("fin")
def _val(cle, i):
    try:
        n = list(cle.noeud["values"])[i]
    except IndexError:
        raise OSError("fin")
    return (n, cle.noeud["values"][n], 1)
faux = types.SimpleNamespace(HKEY_LOCAL_MACHINE="HKLM", HKEY_CURRENT_USER="HKCU", OpenKey=_ouvrir, QueryValueEx=_valeur, EnumKey=_sous, EnumValue=_val)
sys.modules["winreg"] = faux
from yacm_app.diagnostic import collecte_windows as W
assert W.systeme() == {"systeme.os": "Windows 11 Pro 24H2", "systeme.build": "26100.2605", "systeme.collecte_detaillee": True}, W.systeme()
assert W.processeur() == {"cpu.nom": "AMD Ryzen 7 7700X 8-Core Processor", "cpu.frequence_base_mhz": 4500, "cpu.coeurs": None}, W.processeur()
gw = W.gpu()
assert [c["nom"] for c in gw["gpu.cartes"]] == ["AMD Radeon RX 6800", "AMD Radeon(TM) Graphics"], gw
assert gw["gpu.cartes"][0]["pilote_version"] == "32.0.21025.10016" and gw["gpu.cartes"][0]["memoire_mo"] == 16384 and gw["gpu.preference_appli"] == "performances", gw
ARBRE[("HKCU", r"Software\Microsoft\DirectX\UserGpuPreferences")]["values"].pop(sys.executable)
assert W.gpu()["gpu.preference_appli"] == "systeme"                        # aucune préférence pour cet exécutable = défaut du système
del ARBRE[("HKCU", r"Software\Microsoft\DirectX\UserGpuPreferences")]
assert W.gpu()["gpu.preference_appli"] == "systeme"                        # clé absente : idem, sans exception
del sys.modules["winreg"]

# ---------------------------------------------------------------------------------------------------- rapport complet (Qt hors écran)
from PySide6.QtWidgets import QApplication
from yacm_engine import i18n
from yacm_app.diagnostic import collecte
L.RACINE = Path("/")
app = QApplication([])
donnees = R.construire(app)
assert set(donnees) == {s for s, _ in schema.SECTIONS} and all(set(donnees[s]) == {c for c, _ in schema.CHAMPS[s]} for s in donnees)   # schéma complet
assert donnees["python"]["version"] and donnees["qt"]["version"] and donnees["processus"]["pid"] == os.getpid() and donnees["ecrans"]["liste"]
assert donnees["alimentation"]["bridage"]["valeur"] in ("oui", "non", "inconnu")
assert donnees["systeme"]["collecte_detaillee"] is (collecte.module_systeme() is not None)
partiel = R.construire(app, sections=["cpu", "memoire"])
assert set(partiel) == {"cpu", "memoire"}
j = json.loads(R.en_json(donnees, date="2026-12-13 12:00:00"))
assert j["format"] == 1 and j["date"] == "2026-12-13 12:00:00" and set(j["donnees"]) == set(donnees)
nom_machine = __import__("platform").node()
assert not nom_machine or len(nom_machine) < 3 or nom_machine.lower() not in R.en_json(donnees).lower()
cles_texte = {}
for code in ("fr", "en", "es"):
    i18n.setup([ROOT / "DATA" / "LANG"], code)
    txt = R.en_texte(donnees, date="2026-12-13 12:00:00")
    cles_texte[code] = re.findall(r"\(([a-z_]+\.[a-z_]+)\)", txt)
    assert txt.startswith("===== ") and "[" in txt and "2026-12-13 12:00:00" in txt
    assert "gpu.cartes" in txt and "alimentation.bridage" in txt
assert cles_texte["fr"] == cles_texte["en"] == cles_texte["es"] and set(cles_texte["fr"]) == set(schema.cles())
i18n.setup([ROOT / "DATA" / "LANG"], "en")
assert "Operating system (systeme.os)" in R.en_texte(donnees) and "unavailable" in R.en_texte(schema.remplir(schema.vide(), {}))
i18n.setup([ROOT / "DATA" / "LANG"], "es")
assert "Sistema operativo (systeme.os)" in R.en_texte(donnees)
i18n.setup([ROOT / "DATA" / "LANG"], "fr")
fr = R.en_texte({"alimentation": {"source": "batterie", "bridage": {"valeur": "oui", "raisons": ["batterie", "gouverneur_powersave"]}}, "gpu": {"cartes": [{"nom": "AMD Radeon RX 6800", "pilote_version": "31.0", "memoire_mo": 16384}], "preference_appli": "performances"}})
assert "oui : sur batterie, gouverneur de fréquence « powersave »" in fr and "- AMD Radeon RX 6800 · pilote 31.0 · 16384 Mo" in fr and "hautes performances" in fr, fr

# ---------------------------------------------------------------------------------------------------- niveau de debug « diagnostic »
from yacm_app import debug
assert "diagnostic" in debug.NIVEAUX and debug.NIVEAUX.index("diagnostic") == 4                     # les autres niveaux gardent leur numéro
assert debug.RULES["diagnostic"] == debug.RULES["normal"] and debug._PY["diagnostic"] == debug._PY["normal"]
bat = (ROOT / "LANCER_DEBUG.bat").read_text(encoding="utf-8")
assert '"%N%"=="5" set L=diagnostic' in bat and 'if "%L%"=="diagnostic" set DEVOPT=' in bat                # pas de « -X dev » pour les mesures
print("OK test_diagnostic")
