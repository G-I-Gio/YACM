"""Numéro de version de l'application : horodatage de l'assemblage (AAAAMMJJ-HHMM), écrit dans le fichier `VERSION` par `tools/horodater.py`
au moment de fabriquer l'archive. Sans ce fichier (copie de travail), la version est « dev »."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def version() -> str:
    try:
        v = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "dev"
    return v if v and len(v) < 40 and v.replace("-", "").isalnum() else "dev"
