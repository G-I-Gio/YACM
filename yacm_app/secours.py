"""Robustesse : verrou d'instance et sauvegarde de secours.

- Une seule instance « principale » par dossier utilisateur (verrou `instance.lock`, QLockFile : un verrou laissé par un processus mort est
  repris tout seul). Une seconde instance ne purge pas `USERDATA/TEMP` (elle effacerait la session de la première) et n'écrit aucune
  sauvegarde de secours.
- La carte ouverte et non enregistrée est copiée régulièrement dans `USERDATA/RECUPERATION/carte.json` ; le fichier est effacé à la fermeture
  normale. S'il existe au démarrage, l'application s'est donc arrêtée anormalement : la carte est proposée à la restauration."""
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path

from PySide6.QtCore import QLockFile

_log = logging.getLogger("yacm")

DOSSIER = "RECUPERATION"
FICHIER = "carte.json"


class Secours:
    def __init__(self, user: Path):
        self.dossier = Path(user) / DOSSIER
        self.verrou = QLockFile(str(Path(user) / "instance.lock"))
        self.verrou.setStaleLockTime(0)                      # la détection se fait par le processus (pid) : jamais de verrou périmé par l'âge
        self.principale = self.verrou.tryLock(0)
        if not self.principale:
            _log.warning("autre instance de YACM détectée : pas de purge du TEMP ni de sauvegarde de secours")

    def liberer(self) -> None:
        if self.principale:
            self.verrou.unlock()
            self.principale = False

    @property
    def fichier(self) -> Path:
        return self.dossier / FICHIER

    def ecrire(self, carte: dict, titre: str, deck: str | None, nom_fichier: str | None) -> bool:
        """Copie atomique de la carte en cours. Sans effet (False) pour une instance secondaire ; ne lève jamais d'exception."""
        if not self.principale:
            return False
        try:
            self.dossier.mkdir(parents=True, exist_ok=True)
            contenu = {"date": time.time(), "titre": titre, "deck": deck, "fichier": nom_fichier, "carte": carte}
            tmp = self.fichier.with_suffix(".json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(contenu, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            tmp.replace(self.fichier)
            return True
        except Exception:
            _log.exception("sauvegarde de secours impossible")
            return False

    def lire(self) -> dict | None:
        """Contenu de la sauvegarde laissée par un arrêt anormal, ou None (absente, illisible, instance secondaire)."""
        if not self.principale or not self.fichier.exists():
            return None
        try:
            d = json.loads(self.fichier.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) and isinstance(d.get("carte"), dict) else None
        except Exception:
            _log.exception("sauvegarde de secours illisible")
            return None

    def effacer(self) -> None:
        if not self.principale:
            return
        for f in (self.fichier, self.fichier.with_suffix(".json.tmp")):
            try:
                f.unlink()
            except FileNotFoundError:
                pass
            except Exception:
                _log.exception("effacement de la sauvegarde de secours impossible")
