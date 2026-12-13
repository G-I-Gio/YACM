"""Export du diagnostic : une archive `.zip` (rapport lisible, instantané JSON, fin du journal si demandé), prête à joindre à un rapport de problème.
Seul endroit du diagnostic qui écrit un fichier, et seulement à l'emplacement que l'utilisateur a choisi."""
from __future__ import annotations

import time
import zipfile
from pathlib import Path

from . import rapport

LIGNES_JOURNAL = 4000                        # fin du journal conservée dans l'archive
OCTETS_JOURNAL = 2 * 1024 * 1024             # on ne relit jamais plus que la fin du fichier


def nom_par_defaut() -> str:
    return time.strftime("diagnostic_%Y%m%d-%H%M.zip")


def fin_du_journal(chemin: Path | None, lignes: int = LIGNES_JOURNAL) -> str | None:
    """Dernières lignes du journal de debug (ou `None` s'il n'y en a pas)."""
    if chemin is None:
        return None
    try:
        with open(chemin, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - OCTETS_JOURNAL))
            texte = f.read().decode("utf-8", "replace")
    except OSError:
        return None
    return "\n".join(texte.splitlines()[-lignes:]) + "\n"


def contenu(donnees: dict, journal: str | None, date: str | None = None, notes: list[str] | None = None) -> dict[str, str]:
    """{nom de fichier dans l'archive: texte} ; tout est masqué (nom d'utilisateur, dossier personnel, machine) avant d'être écrit."""
    fichiers = {"rapport.txt": rapport.en_texte(donnees, date, notes), "rapport.json": rapport.en_json(donnees, date)}
    if journal:
        fichiers["journal.txt"] = rapport.masquer(journal)
    return fichiers


def ecrire_archive(chemin: str | Path, fichiers: dict[str, str]) -> None:
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, texte in fichiers.items():
            z.writestr(nom, texte)
