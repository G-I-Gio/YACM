"""Niveau B sous Windows : lectures seules du registre et appels système (`ctypes`), aucun programme lancé, rien n'est modifié.
Chaque fonction renvoie un dictionnaire plat « section.cle » ; `collecte` les protège une à une (une lecture qui échoue donne « indisponible »)."""
from __future__ import annotations

import ctypes
import logging
import os
import sys
from ctypes import wintypes

from . import analyse

_log = logging.getLogger("yacm.diagnostic")
HKLM, HKCU = "HKLM", "HKCU"
CLASSE_AFFICHAGE = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"


def _racine(nom: str):
    import winreg
    return winreg.HKEY_LOCAL_MACHINE if nom == HKLM else winreg.HKEY_CURRENT_USER


def _reg(racine: str, chemin: str, nom: str, defaut=None):
    """Valeur du registre, ou `defaut` si la clé ou la valeur n'existe pas."""
    import winreg
    try:
        with winreg.OpenKey(_racine(racine), chemin) as cle:
            return winreg.QueryValueEx(cle, nom)[0]
    except OSError:
        return defaut


def _sous_cles(racine: str, chemin: str) -> list[str]:
    import winreg
    noms = []
    try:
        with winreg.OpenKey(_racine(racine), chemin) as cle:
            i = 0
            while True:
                noms.append(winreg.EnumKey(cle, i))
                i += 1
    except OSError:                         # fin de l'énumération, ou clé absente
        _log.debug("sous-clés de %s : fin ou clé absente", chemin)
    return noms


def systeme() -> dict:
    nt = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
    build = _reg(HKLM, nt, "CurrentBuild")
    ubr = _reg(HKLM, nt, "UBR")
    return {"systeme.os": analyse.nom_windows(_reg(HKLM, nt, "ProductName"), build, _reg(HKLM, nt, "DisplayVersion")),
            "systeme.build": f"{build}.{ubr}" if build and ubr is not None else build, "systeme.collecte_detaillee": True}


def processeur() -> dict:
    cle = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
    nom = _reg(HKLM, cle, "ProcessorNameString")
    mhz = _reg(HKLM, cle, "~MHz")
    return {"cpu.nom": " ".join(str(nom).split()) if nom else None, "cpu.frequence_base_mhz": mhz if isinstance(mhz, int) else None,
            "cpu.coeurs": _essayer(_coeurs)}


def _coeurs() -> int | None:
    """Cœurs physiques : `GetLogicalProcessorInformationEx(RelationProcessorCore)` (premier appel pour la taille, second pour les données)."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetLogicalProcessorInformationEx.argtypes = [wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
    taille = wintypes.DWORD(0)
    k32.GetLogicalProcessorInformationEx(0, None, ctypes.byref(taille))          # échoue volontairement : renseigne la taille nécessaire
    if not taille.value:
        return None
    tampon = ctypes.create_string_buffer(taille.value)
    if not k32.GetLogicalProcessorInformationEx(0, tampon, ctypes.byref(taille)):
        return None
    return analyse.compter_coeurs(tampon.raw[:taille.value])


class _EtatMemoire(ctypes.Structure):
    _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD), ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def memoire() -> dict:
    etat = _EtatMemoire()
    etat.dwLength = ctypes.sizeof(etat)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(etat)):
        return {}
    return {"memoire.totale_mo": etat.ullTotalPhys // (1024 * 1024), "memoire.disponible_mo": etat.ullAvailPhys // (1024 * 1024)}


def _valeurs_carte(sous_cle: str) -> dict:
    chemin = f"{CLASSE_AFFICHAGE}\\{sous_cle}"
    noms = ("DriverDesc", "DriverVersion", "DriverDate", "ProviderName", "HardwareInformation.qwMemorySize")
    return {n: _reg(HKLM, chemin, n) for n in noms}


def gpu() -> dict:
    """Cartes graphiques d'après le registre (nom, fournisseur, pilote, date, mémoire vidéo) et préférence de Windows pour l'application (par exécutable)."""
    cartes = [c for c in (analyse.gpu_registre(_valeurs_carte(s)) for s in _sous_cles(HKLM, CLASSE_AFFICHAGE) if s.isdigit()) if c]
    import winreg
    pref = ""                                # aucune préférence enregistrée pour cet exécutable = « par défaut du système »
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\DirectX\UserGpuPreferences") as cle:
            pref = next((v for n, v, _ in _valeurs(winreg, cle) if os.path.normcase(n) == os.path.normcase(sys.executable)), "")
    except OSError:
        _log.debug("aucune préférence GPU par application dans le registre")
    return {"gpu.cartes": cartes, "gpu.preference_appli": analyse.preference_gpu(pref)}


def _valeurs(winreg, cle):
    i = 0
    while True:
        try:
            yield winreg.EnumValue(cle, i)
        except OSError:
            return
        i += 1


class _EtatAlim(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte), ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", wintypes.DWORD), ("BatteryFullLifeTime", wintypes.DWORD)]


class _Guid(ctypes.Structure):
    _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

    def texte(self) -> str:
        fin = "".join(f"{b:02x}" for b in self.d4)
        return f"{self.d1:08x}-{self.d2:04x}-{self.d3:04x}-{fin[:4]}-{fin[4:]}"


def alimentation() -> dict:
    plat = alimentation_source()
    plat.update(alimentation_plan())
    plat["alimentation.mode"] = _essayer(_mode_alimentation)
    return plat


def alimentation_plan() -> dict:
    return {"alimentation.plan": analyse.guid_plan(_reg(HKLM, r"SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes", "ActivePowerScheme"))}


def alimentation_mode() -> dict:
    return {"alimentation.mode": _essayer(_mode_alimentation)}


def alimentation_source() -> dict:
    """Secteur ou batterie, charge, économiseur : un seul appel système, rapide."""
    etat = _EtatAlim()
    plat: dict = {}
    if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(etat)):
        plat["alimentation.source"] = {1: "secteur", 0: "batterie"}.get(etat.ACLineStatus)
        plat["alimentation.charge_pct"] = etat.BatteryLifePercent if etat.BatteryLifePercent <= 100 else None
        plat["alimentation.batterie_presente"] = None if etat.BatteryFlag == 255 else not (etat.BatteryFlag & 128)
        plat["alimentation.economiseur"] = bool(etat.SystemStatusFlag & 1)
    return plat


def _essayer(f, *args):
    """Résultat de `f`, ou `None` si l'appel système n'existe pas (Windows plus ancien) ou échoue : une valeur manquante ne fait pas perdre les autres."""
    try:
        return f(*args)
    except (OSError, AttributeError, ValueError, ctypes.ArgumentError):
        _log.debug("appel système indisponible : %s", getattr(f, "__name__", f), exc_info=True)
        return None


def _mode_alimentation() -> str | None:
    """Curseur « mode d'alimentation » de Windows 10/11 (superposition active)."""
    guid = _Guid()
    if ctypes.WinDLL("powrprof").PowerGetEffectiveOverlayScheme(ctypes.byref(guid)) != 0:
        return None
    return analyse.guid_mode(guid.texte())


class _MemoireProcessus(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


class _EntreeThread(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ThreadID", wintypes.DWORD), ("th32OwnerProcessID", wintypes.DWORD),
                ("tpBasePri", wintypes.LONG), ("tpDeltaPri", wintypes.LONG), ("dwFlags", wintypes.DWORD)]


def _threads_systeme(k32) -> int | None:
    """Threads du processus d'après un instantané de la liste des threads du système (lecture seule ; l'instantané est refermé)."""
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Thread32First.argtypes = k32.Thread32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(_EntreeThread)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    instantane = k32.CreateToolhelp32Snapshot(0x4, 0)                        # TH32CS_SNAPTHREAD
    if instantane in (None, wintypes.HANDLE(-1).value):
        return None
    try:
        entree = _EntreeThread()
        entree.dwSize = ctypes.sizeof(entree)
        pid, n = os.getpid(), 0
        ok = k32.Thread32First(instantane, ctypes.byref(entree))
        while ok:
            n += entree.th32OwnerProcessID == pid
            ok = k32.Thread32Next(instantane, ctypes.byref(entree))
        return n or None
    finally:
        k32.CloseHandle(instantane)


class _Bridage(ctypes.Structure):
    _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]


def _processus_courant():
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    return k32, k32.GetCurrentProcess()


def _mode_efficacite(k32, h) -> str | None:
    """Lecture seule du réglage « économie d'énergie » du processus (ProcessPowerThrottling) : forcé / désactivé / laissé à Windows."""
    etat = _Bridage(Version=1)
    k32.GetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    if not k32.GetProcessInformation(h, 4, ctypes.byref(etat), ctypes.sizeof(etat)):
        return None
    if not etat.ControlMask & 1:
        return "automatique"
    return "force" if etat.StateMask & 1 else "desactive"


def _modules(h) -> list[str]:
    psapi = ctypes.WinDLL("psapi")
    psapi.EnumProcessModules.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.HMODULE), wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    psapi.GetModuleFileNameExW.argtypes = [wintypes.HANDLE, wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD]
    tableau = (wintypes.HMODULE * 2048)()
    besoin = wintypes.DWORD()
    if not psapi.EnumProcessModules(h, tableau, ctypes.sizeof(tableau), ctypes.byref(besoin)):
        return []
    chemins = []
    tampon = ctypes.create_unicode_buffer(1024)
    for i in range(min(besoin.value // ctypes.sizeof(wintypes.HMODULE), len(tableau))):
        if psapi.GetModuleFileNameExW(h, tableau[i], tampon, 1024):
            chemins.append(tampon.value)
    return chemins


def processus_leger() -> dict:
    """Mémoire et mode efficacité seulement, pour l'échantillonneur : sans la liste des modules ni celle des threads du système (≈ 100 ms à elles deux)."""
    k32, h = _processus_courant()
    plat: dict = {"processus.mode_efficacite": _essayer(_mode_efficacite, k32, h)}
    plat.update(_memoire_processus(h))
    return plat


def _memoire_processus(h) -> dict:
    mem = _MemoireProcessus()
    mem.cb = ctypes.sizeof(mem)
    psapi = ctypes.WinDLL("psapi")
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MemoireProcessus), wintypes.DWORD]
    if not psapi.GetProcessMemoryInfo(h, ctypes.byref(mem), mem.cb):
        return {}
    return {"processus.memoire_mo": mem.WorkingSetSize // (1024 * 1024), "processus.memoire_pic_mo": mem.PeakWorkingSetSize // (1024 * 1024)}


def processus() -> dict:
    k32, h = _processus_courant()
    plat: dict = {"processus.mode_efficacite": _essayer(_mode_efficacite, k32, h), "_modules": _essayer(_modules, h),
                  "processus.threads": _essayer(_threads_systeme, k32)}
    if plat["_modules"] is None:
        del plat["_modules"]
    plat.update(_memoire_processus(h))
    return plat


def exclusions() -> list[str]:
    """Dossier de Windows : ses modules ne sont pas « étrangers »."""
    return [os.environ.get("SystemRoot", r"C:\Windows")]


COLLECTEURS = (systeme, processeur, memoire, gpu, alimentation, processus)
