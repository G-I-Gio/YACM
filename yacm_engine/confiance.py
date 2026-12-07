"""Confiance accordée au code Python (aucune dépendance à Qt) : un seul registre pour les nœuds des packs et pour les extensions.

Une « source de code » est un dossier qui contient du Python : un pack (`kind="pack"`, scripts `.py` de ses nœuds) ou une extension
(`kind="extension"`, tous ses fichiers : scripts, bibliothèques embarquées, binaires). Chaque source est désignée par `kind:id`.
Règles communes :
- une source livrée avec l'application est de confiance ;
- sinon le code ne s'exécute que si l'utilisateur l'a autorisé pour CETTE source (empreinte SHA-256 : un fichier modifié redemande
  l'autorisation) ou, pour les packs seulement, « pour tous les packs externes » ;
- une source sans code n'a rien à autoriser.
Le registre vit dans la configuration de l'utilisateur sous la clé `confiance`.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

CLE = "confiance"
BINAIRES = (".pyd", ".so", ".dll", ".dylib")
_IGNORES = {"__pycache__"}


def source_key(kind: str, ident: str) -> str:
    return f"{kind}:{ident}"


def code_files(folder, kind: str = "pack") -> list[str]:
    """Fichiers de code d'une source (chemins relatifs, triés) : les scripts `.py` pour un pack ; tous les fichiers (hors caches
    `__pycache__`) pour une extension, dont les bibliothèques embarquées et les binaires."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    if kind == "pack":
        found = (p for p in folder.rglob("*.py") if p.is_file())
    else:
        found = (p for p in folder.rglob("*") if p.is_file() and not (set(p.relative_to(folder).parts) & _IGNORES))
    return sorted(p.relative_to(folder).as_posix() for p in found)


def code_hash(folder, kind: str = "pack") -> str:
    """Empreinte SHA-256 des fichiers de code (chemins + contenus, fins de ligne normalisées) : change dès qu'un fichier est modifié, ajouté ou retiré."""
    h = hashlib.sha256()
    for rel in code_files(folder, kind):
        contenu = (Path(folder) / rel).read_bytes()
        if Path(rel).suffix.lower() not in BINAIRES:
            contenu = contenu.replace(b"\r\n", b"\n")                  # fins de ligne Windows ou Unix : même empreinte (le dépôt normalise le texte)
        h.update(rel.encode("utf-8") + b"\0" + contenu + b"\0")
    return h.hexdigest()


def binaries(files: list[str]) -> list[str]:
    return [f for f in files if Path(f).suffix.lower() in BINAIRES]


class Registre:
    """Décisions de l'utilisateur. `get()` renvoie la configuration, `put(cle, valeur)` l'enregistre (fournis par l'application)."""

    def __init__(self, get, put):
        self._get, self._put = get, put

    def _data(self) -> dict:
        cfg = self._get() or {}
        d = cfg.get(CLE)
        return d if isinstance(d, dict) else {}

    def _save(self, d: dict) -> None:
        self._put(CLE, d)

    @property
    def tous_les_packs(self) -> bool:
        return bool(self._data().get("tous_les_packs"))

    def approved_hash(self, kind: str, ident: str):
        return (self._data().get("autorise") or {}).get(source_key(kind, ident))

    def info(self, kind: str, ident: str, folder, livre: bool = False) -> dict:
        """{id, cle, kind, scripts, binaires, hash, livre, approuve, global, change} : tout ce qu'il faut pour décider ou demander."""
        files = code_files(folder, kind)
        h = code_hash(folder, kind) if files else ""
        known = self.approved_hash(kind, ident)
        return {"id": ident, "cle": source_key(kind, ident), "kind": kind, "scripts": files, "binaires": binaries(files), "hash": h,
                "livre": bool(livre), "approuve": bool(files) and known == h,
                "global": kind == "pack" and self.tous_les_packs, "change": bool(files) and known is not None and known != h}

    def trusted(self, kind: str, ident: str, folder, livre: bool = False) -> bool:
        """Le code de cette source peut-il s'exécuter ? (aucun code, livrée, autorisée pour elle ou pour tous les packs)"""
        i = self.info(kind, ident, folder, livre)
        return not i["scripts"] or i["livre"] or i["approuve"] or i["global"]

    def needs_decision(self, kind: str, ident: str, folder, livre: bool = False) -> dict | None:
        i = self.info(kind, ident, folder, livre)
        return i if i["scripts"] and not (i["livre"] or i["approuve"] or i["global"]) else None

    def approve(self, kind: str, ident: str, folder, tous_les_packs: bool = False, memoriser: bool = True) -> dict:
        """Autorise cette source (empreinte actuelle) ; `tous_les_packs` : « j'accepte les risques » pour tous les packs externes."""
        i = self.info(kind, ident, folder)
        d = dict(self._data())
        if memoriser:
            d["autorise"] = {**(d.get("autorise") or {}), i["cle"]: i["hash"]}
        if tous_les_packs and kind == "pack":
            d["tous_les_packs"] = True
        self._save(d)
        return i

    def revoke(self, kind: str, ident: str) -> None:
        d = dict(self._data())
        d["autorise"] = {k: v for k, v in (d.get("autorise") or {}).items() if k != source_key(kind, ident)}
        self._save(d)

    def revoke_all(self) -> None:
        """Oublie toutes les autorisations (l'interrupteur général des extensions est un réglage : il reste tel quel)."""
        d = {"extensions_actives": True} if self.extensions_actives else {}
        if self._data().get("extensions_activees"):               # cases cochées : ce sont des réglages, elles restent
            d["extensions_activees"] = list(self._data()["extensions_activees"])
        self._save(d)

    @property
    def extensions_actives(self) -> bool:
        """Interrupteur général des extensions : désactivé tant que l'utilisateur ne l'a pas activé."""
        return bool(self._data().get("extensions_actives"))

    def set_extensions_actives(self, on: bool) -> None:
        d = dict(self._data())
        d["extensions_actives"] = bool(on)
        self._save(d)

    def extension_activee(self, uid: str) -> bool:
        """Case à cocher d'une extension : décochée tant que l'utilisateur ne l'a pas cochée (même pour une extension livrée)."""
        return uid in (self._data().get("extensions_activees") or [])

    def set_extension_activee(self, uid: str, on: bool) -> None:
        d = dict(self._data())
        cur = [u for u in (d.get("extensions_activees") or []) if u != uid]
        d["extensions_activees"] = cur + [uid] if on else cur
        self._save(d)

    def migrate_legacy(self) -> None:
        """Anciennes clés (`code_approuve`, `code_risques_acceptes`) reprises dans le registre unique, une seule fois."""
        cfg = self._get() or {}
        if CLE in cfg or not (cfg.get("code_approuve") or cfg.get("code_risques_acceptes")):
            return
        self._save({"autorise": {source_key("pack", k): v for k, v in (cfg.get("code_approuve") or {}).items()},
                    "tous_les_packs": bool(cfg.get("code_risques_acceptes"))})
