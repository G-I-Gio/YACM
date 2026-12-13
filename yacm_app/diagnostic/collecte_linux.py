"""Niveau B sous Linux : lectures seules de /proc et /sys (aucun programme lancé). Chaque lecture qui échoue donne simplement « indisponible »."""
from __future__ import annotations

import os
from pathlib import Path

from . import analyse

RACINE = Path("/")                       # remplaçable dans les tests : une arborescence /proc et /sys enregistrée


def _lire(chemin: str | Path) -> str | None:
    try:
        return (RACINE / str(chemin).lstrip("/")).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def _lien(chemin: str) -> str | None:
    try:
        return os.path.basename(os.readlink(RACINE / chemin.lstrip("/")))
    except OSError:
        return None


def _entier_khz_en_mhz(texte: str | None) -> int | None:
    try:
        return int(texte) // 1000 if texte else None
    except ValueError:
        return None


def systeme() -> dict:
    return {"systeme.os": analyse.os_release(_lire("/etc/os-release") or ""), "systeme.session": os.environ.get("XDG_SESSION_TYPE") or None,
            "systeme.collecte_detaillee": True}


def processeur() -> dict:
    plat = analyse.cpuinfo(_lire("/proc/cpuinfo") or "")
    cpufreq = "/sys/devices/system/cpu/cpu0/cpufreq/"
    plat.update({"cpu.frequence_mhz": _entier_khz_en_mhz(_lire(cpufreq + "scaling_cur_freq")),
                 "cpu.frequence_max_mhz": _entier_khz_en_mhz(_lire(cpufreq + "cpuinfo_max_freq")), "cpu.gouverneur": _lire(cpufreq + "scaling_governor")})
    return plat


def memoire() -> dict:
    return analyse.meminfo(_lire("/proc/meminfo") or "")


def gpu() -> dict:
    """Une carte par /sys/class/drm/cardN (les connecteurs `cardN-…` sont ignorés) : identifiants PCI, pilote, version du pilote si le noyau la donne."""
    cartes = []
    try:
        entrees = sorted(p.name for p in (RACINE / "sys/class/drm").iterdir() if p.name.startswith("card") and p.name[4:].isdigit())
    except OSError:
        entrees = []
    for e in entrees:
        base = f"/sys/class/drm/{e}/device/"
        pilote = _lien(base + "driver")
        version = _lire(f"/sys/module/{pilote}/version") if pilote else None
        if pilote == "nvidia" and not version:
            version = (_lire("/proc/driver/nvidia/version") or "").splitlines()[0] if _lire("/proc/driver/nvidia/version") else None
        cartes.append(analyse.pci_gpu(_lire(base + "vendor"), _lire(base + "device"), pilote, version))
    return {"gpu.cartes": cartes}


def alimentation() -> dict:
    fournitures = []
    try:
        dossiers = sorted(p for p in (RACINE / "sys/class/power_supply").iterdir())
    except OSError:
        dossiers = []
    for d in dossiers:
        fournitures.append({c: _lire(f"/sys/class/power_supply/{d.name}/{c}") for c in ("type", "status", "online", "capacity")})
    return analyse.batterie_linux(fournitures)


def processus() -> dict:
    plat = analyse.statut_proc(_lire("/proc/self/status") or "")
    plat["_modules"] = analyse.maps_modules(_lire("/proc/self/maps") or "")
    return plat


def processus_leger() -> dict:
    """Mémoire du processus seulement (sans la lecture de `/proc/self/maps`), pour l'échantillonneur."""
    return analyse.statut_proc(_lire("/proc/self/status") or "")


def exclusions() -> list[str]:
    """Dossiers « normaux » des modules chargés (système) ; les dossiers de Python et de YACM sont ajoutés par `collecte`."""
    return ["/usr/lib", "/lib", "/usr/lib64", "/lib64", "/usr/local/lib"]


COLLECTEURS = (systeme, processeur, memoire, gpu, alimentation, processus)
