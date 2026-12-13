"""Analyseurs purs du diagnostic : du texte ou des valeurs brutes vers des valeurs du schéma. Aucune lecture de fichier ni appel système ici
(la collecte les fournit), pour que tout se teste sous n'importe quel système avec des exemples enregistrés."""
from __future__ import annotations

import os
import re
import struct

FOURNISSEURS_PCI = {0x1002: "AMD", 0x10DE: "NVIDIA", 0x8086: "Intel", 0x1022: "AMD", 0x1414: "Microsoft", 0x15AD: "VMware", 0x1AF4: "Red Hat (virtio)"}
GUID_PLANS = {
    "381b4222-f694-41f0-9685-ff5bb260df2e": "equilibre",
    "a1841308-3541-4fab-bc81-f71556f20b4a": "economie",
    "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "performances",
}
GUID_MODES = {
    "00000000-0000-0000-0000-000000000000": "equilibre",
    "961cc777-2547-4f9d-8174-7d86181b8a7a": "economie",
    "3af9b8d9-7c97-431d-ad78-34a8bfea439f": "performances_ameliorees",
    "ded574b5-45a0-4f42-8737-46345c09c238": "meilleures_performances",
}


def _entier(valeur, defaut=None):
    try:
        return int(str(valeur).strip(), 0)
    except (TypeError, ValueError):
        return defaut


def nom_windows(produit: str | None, build, version: str | None) -> str | None:
    """« Windows 11 Pro 24H2 » : le registre dit encore « Windows 10 » pour Windows 11 (build ≥ 22000)."""
    if not produit:
        return None
    if (_entier(build, 0) or 0) >= 22000:
        produit = produit.replace("Windows 10", "Windows 11")
    return f"{produit} {version}".strip() if version else produit


def os_release(texte: str) -> str | None:
    """`PRETTY_NAME` de /etc/os-release."""
    for ligne in texte.splitlines():
        if ligne.startswith("PRETTY_NAME="):
            return ligne.partition("=")[2].strip().strip('"') or None
    return None


def cpuinfo(texte: str) -> dict:
    """Nom du modèle et nombre de processeurs logiques d'après /proc/cpuinfo ; cœurs physiques si `cpu cores` est donné (par socket)."""
    nom, logiques, coeurs, sockets = None, 0, None, set()
    for ligne in texte.splitlines():
        cle, _, val = ligne.partition(":")
        cle, val = cle.strip(), val.strip()
        if cle == "model name" and nom is None:
            nom = val or None
        elif cle == "processor":
            logiques += 1
        elif cle == "cpu cores" and coeurs is None:
            coeurs = _entier(val)
        elif cle == "physical id":
            sockets.add(val)
    return {"cpu.nom": nom, "cpu.threads": logiques or None, "cpu.coeurs": coeurs * max(1, len(sockets)) if coeurs else None}


def meminfo(texte: str) -> dict:
    """Mémoire totale et disponible (Mo) d'après /proc/meminfo (valeurs en ko)."""
    vals = {}
    for ligne in texte.splitlines():
        cle, _, val = ligne.partition(":")
        n = _entier(val.split()[0]) if val.split() else None
        if n is not None:
            vals[cle.strip()] = n // 1024
    return {"memoire.totale_mo": vals.get("MemTotal"), "memoire.disponible_mo": vals.get("MemAvailable")}


def _ko_en_mo(valeur: str | None) -> int | None:
    n = _entier(valeur.split()[0]) if valeur and valeur.split() else None
    return n // 1024 if n is not None else None


def statut_proc(texte: str) -> dict:
    """Mémoire résidente et pic (Mo), threads d'après /proc/self/status."""
    vals = {}
    for ligne in texte.splitlines():
        cle, _, val = ligne.partition(":")
        vals[cle.strip()] = val.strip()
    return {"processus.memoire_mo": _ko_en_mo(vals.get("VmRSS")), "processus.memoire_pic_mo": _ko_en_mo(vals.get("VmHWM")),
            "processus.threads": _entier(vals.get("Threads"))}


def maps_modules(texte: str) -> list[str]:
    """Fichiers de bibliothèques chargés d'après /proc/self/maps (chemins absolus uniques, ordre d'apparition)."""
    vus: dict[str, None] = {}
    for ligne in texte.splitlines():
        parties = ligne.split(None, 5)
        if len(parties) == 6 and parties[5].startswith("/") and (".so" in parties[5] or parties[5].endswith(".dll")):
            vus.setdefault(parties[5].replace(" (deleted)", ""), None)
    return list(vus)


def pci_gpu(vendor: str | None, device: str | None, pilote: str | None, version: str | None = None) -> dict:
    """Une carte graphique d'après /sys/class/drm : identifiants PCI (hexadécimaux) et pilote ; le nom commercial vient d'une commande facultative (lot suivant)."""
    v, d = _entier(vendor), _entier(device)
    nom = f"PCI {v:04x}:{d:04x}" if v is not None and d is not None else None
    return {"nom": nom, "fournisseur": FOURNISSEURS_PCI.get(v), "pilote": pilote, "pilote_version": version, "pilote_date": None, "memoire_mo": None, "type": None}


def gpu_registre(valeurs: dict) -> dict | None:
    """Une carte graphique d'après une sous-clé de classe d'affichage du registre Windows (`DriverDesc`, `DriverVersion`, `DriverDate`, `ProviderName`,
    `HardwareInformation.qwMemorySize`). `None` si la sous-clé ne décrit pas de carte."""
    nom = valeurs.get("DriverDesc")
    if not nom:
        return None
    memoire = valeurs.get("HardwareInformation.qwMemorySize")
    if isinstance(memoire, (bytes, bytearray)):
        memoire = int.from_bytes(memoire[:8], "little")
    return {"nom": str(nom), "fournisseur": valeurs.get("ProviderName"), "pilote": None, "pilote_version": valeurs.get("DriverVersion"),
            "pilote_date": valeurs.get("DriverDate"), "memoire_mo": memoire // (1024 * 1024) if isinstance(memoire, int) and memoire > 0 else None, "type": None}


def preference_gpu(valeur: str | None) -> str | None:
    """« GpuPreference=2; » (registre Windows, par application) -> code : 0 système, 1 économie, 2 hautes performances."""
    m = re.search(r"GpuPreference=(\d+)", valeur or "")
    return {0: "systeme", 1: "economie", 2: "performances"}.get(int(m.group(1))) if m else "systeme" if valeur is not None else None


def guid_plan(guid: str | None) -> str | None:
    return GUID_PLANS.get((guid or "").lower().strip("{}")) if guid else None


def guid_mode(guid: str | None) -> str | None:
    return GUID_MODES.get((guid or "").lower().strip("{}")) if guid else None


def batterie_linux(fournitures: list[dict]) -> dict:
    """Source et charge d'après les entrées de /sys/class/power_supply (`type`, `status`, `online`, `capacity`)."""
    batteries = [f for f in fournitures if f.get("type") == "Battery"]
    secteur = [f for f in fournitures if f.get("type") == "Mains"]
    charge = next((_entier(b.get("capacity")) for b in batteries if _entier(b.get("capacity")) is not None), None)
    if any(_entier(s.get("online")) == 1 for s in secteur) or any(b.get("status") in ("Charging", "Full") for b in batteries):
        source = "secteur"
    elif any(b.get("status") == "Discharging" for b in batteries):
        source = "batterie"
    else:
        source = "secteur" if secteur and not batteries else None
    return {"alimentation.source": source, "alimentation.charge_pct": charge, "alimentation.batterie_presente": bool(batteries)}


def bridage(plat: dict) -> dict:
    """Constat (jamais une action) : `{"valeur": "oui" | "non" | "inconnu", "raisons": [codes]}` d'après les valeurs déjà collectées."""
    g = plat.get
    raisons = []
    if g("alimentation.source") == "batterie":
        raisons.append("batterie")
    if g("alimentation.economiseur") is True:
        raisons.append("economiseur")
    if g("alimentation.plan") == "economie":
        raisons.append("plan_economie")
    if g("alimentation.mode") == "economie":
        raisons.append("mode_economie")
    if g("processus.mode_efficacite") == "force":
        raisons.append("processus_bride")
    if g("cpu.gouverneur") == "powersave":
        raisons.append("gouverneur_powersave")
    connu = any(g(k) is not None for k in ("alimentation.source", "alimentation.plan", "alimentation.mode", "cpu.gouverneur", "processus.mode_efficacite"))
    return {"valeur": "oui" if raisons else "non" if connu else "inconnu", "raisons": raisons}


def _norm(chemin: str) -> str:
    return os.path.normcase(chemin).replace("\\", "/").rstrip("/").lower()


def modules_etrangers(chemins: list[str], exclusions: list[str], limite: int = 200) -> list[str]:
    """Modules chargés qui ne viennent ni de Windows (ou du système), ni de Python, ni de YACM : ce sont ceux qu'un logiciel tiers (capture d'écran,
    surcouche, antivirus) peut avoir injectés dans le processus."""
    ex = [_norm(e) + "/" for e in exclusions if e]
    etrangers = [c for c in chemins if not any(_norm(c).startswith(e) for e in ex)]
    return etrangers[:limite]


def compter_coeurs(octets: bytes) -> int | None:
    """Cœurs physiques d'après le résultat brut de `GetLogicalProcessorInformationEx(RelationProcessorCore)` : une suite d'enregistrements
    (`Relationship` puis `Size`, 4 octets chacun) ; chaque enregistrement de type 0 est un cœur."""
    nb, pos = 0, 0
    while pos + 8 <= len(octets):
        relation, taille = struct.unpack_from("<II", octets, pos)
        if taille < 8:
            break
        nb += relation == 0
        pos += taille
    return nb or None


def lspci_gpus(texte: str) -> dict[tuple[int, int], tuple[str, str]]:
    """{(fournisseur, appareil): (nom du fournisseur, nom commercial)} pour les cartes graphiques d'une sortie de `lspci -mm -nn`
    (« 03:00.0 "VGA compatible controller [0300]" "Advanced Micro Devices, Inc. [AMD/ATI] [1002]" "Navi 21 [Radeon RX 6800] [73bf]" … »)."""
    cartes = {}
    for ligne in texte.splitlines():
        champs = re.findall(r'"([^"]*)"', ligne)
        if len(champs) < 3 or not re.search(r"\[03[0-9a-f]{2}\]", champs[0]):          # classe PCI 03xx : contrôleur d'affichage
            continue
        v = re.search(r"\[([0-9a-f]{4})\]$", champs[1])
        d = re.search(r"\[([0-9a-f]{4})\]$", champs[2])
        if v and d:
            nom = re.sub(r"\s*\[[0-9a-f]{4}\]$", "", champs[2])
            cartes[(int(v.group(1), 16), int(d.group(1), 16))] = (re.sub(r"\s*\[[0-9a-f]{4}\]$", "", champs[1]), nom)
    return cartes


def appliquer_noms_gpu(cartes: list[dict], table: dict) -> list[dict]:
    """Remplace le nom « PCI xxxx:yyyy » des cartes par le nom commercial trouvé dans `table` (les autres restent telles quelles)."""
    for c in cartes:
        m = re.match(r"PCI ([0-9a-f]{4}):([0-9a-f]{4})$", c.get("nom") or "")
        trouve = table.get((int(m.group(1), 16), int(m.group(2), 16))) if m else None
        if trouve:
            c["fournisseur"], c["nom"] = trouve
    return cartes


def nom_plan_powercfg(texte: str) -> str | None:
    """Nom du plan d'alimentation dans la sortie de `powercfg /getactivescheme` (« GUID du modèle de gestion de l'alimentation : … (Équilibré) »)."""
    m = re.search(r"\(([^()]+)\)\s*$", (texte or "").strip().splitlines()[-1] if (texte or "").strip() else "")
    return m.group(1).strip() if m else None
