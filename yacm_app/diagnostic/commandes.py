"""Commandes externes du diagnostic (niveau C, enrichissement facultatif) : liste fixe, lancée seulement avec le consentement de l'utilisateur.

Garde-fous : aucune commande n'est construite à partir d'une saisie ni passée par un shell (liste de paramètres), chacune a un délai maximum, la sortie est
tronquée, et un programme absent ou en échec n'arrête rien. Toutes sont en lecture seule et ne demandent aucun droit d'administrateur."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from yacm_engine.i18n import N_

_log = logging.getLogger("yacm.diagnostic")
SORTIE_MAX = 64 * 1024                          # caractères conservés de la sortie d'une commande


@dataclass(frozen=True)
class Commande:
    id: str
    programme: str
    args: tuple
    systeme: str                                 # « linux » ou « win32 »
    pourquoi: str                                # texte à traduire (N_)
    delai_s: float = 5.0

    @property
    def ligne(self) -> str:
        return " ".join((self.programme, *self.args))


COMMANDES = (
    Commande("lspci", "lspci", ("-mm", "-nn"), "linux",
             N_("Donne le nom commercial de la carte graphique (le système n'en fournit que les identifiants)."), 5.0),
    Commande("powercfg", "powercfg.exe", ("/getactivescheme",), "win32",
             N_("Donne le nom du plan d'alimentation actif, y compris un plan personnalisé."), 5.0),
)


def applicables(plateforme: str | None = None) -> list[Commande]:
    """Commandes prévues pour ce système."""
    plateforme = plateforme or sys.platform
    sys_courant = "win32" if plateforme == "win32" else "linux" if plateforme.startswith("linux") else ""
    return [c for c in COMMANDES if c.systeme == sys_courant]


def empreinte(commandes: list[Commande]) -> str:
    """Empreinte de la liste (programmes et paramètres) : si elle change, le consentement mémorisé n'est plus valable."""
    corps = json.dumps([[c.id, c.programme, list(c.args)] for c in commandes], sort_keys=True)
    return hashlib.sha256(corps.encode("utf-8")).hexdigest()[:16]


def _chemin(c: Commande) -> str | None:
    """Chemin du programme : dossier système de Windows (jamais le dossier courant), ou le `PATH` ailleurs."""
    if c.systeme == "win32":
        p = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / c.programme
        return str(p) if p.exists() else None
    return shutil.which(c.programme)


def _decoder(octets: bytes) -> str:
    for codage in (("oem",) if sys.platform == "win32" else ()) + ("utf-8",):
        try:
            return octets.decode(codage)[:SORTIE_MAX]
        except (UnicodeDecodeError, LookupError):
            continue
    return octets.decode("utf-8", "replace")[:SORTIE_MAX]


def lancer(c: Commande) -> dict:
    """Lance une commande : `{"id", "ligne", "etat", "duree_ms", "sortie"}`. `etat` : lancee, absente ou echec ; jamais d'exception."""
    res = {"id": c.id, "ligne": c.ligne, "etat": "absente", "duree_ms": 0, "sortie": ""}
    chemin = _chemin(c)
    if chemin is None:
        return res
    debut = time.perf_counter()
    options = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if sys.platform == "win32" else {}
    try:
        fini = subprocess.run([chemin, *c.args], capture_output=True, timeout=c.delai_s, check=False, stdin=subprocess.DEVNULL, **options)
        res["etat"] = "lancee" if fini.returncode == 0 else "echec"
        res["sortie"] = _decoder(fini.stdout)
    except (OSError, subprocess.SubprocessError):
        _log.debug("commande %s en échec", c.ligne, exc_info=True)
        res["etat"] = "echec"
    res["duree_ms"] = round((time.perf_counter() - debut) * 1000)
    return res


def executer(autorise: bool, plateforme: str | None = None) -> list[dict]:
    """Résultat de chaque commande prévue : lancée si `autorise`, sinon « refusee » (rien n'est lancé)."""
    sortie = []
    for c in applicables(plateforme):
        sortie.append(lancer(c) if autorise else {"id": c.id, "ligne": c.ligne, "etat": "refusee", "duree_ms": 0, "sortie": ""})
    return sortie
