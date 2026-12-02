"""Écrit le numéro de version (heure de Paris, AAAAMMJJ-HHMM) dans `VERSION` à la racine du dossier donné (défaut : le dépôt).
À lancer au moment de fabriquer l'archive à livrer :  python tools/horodater.py [DOSSIER]"""
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

racine = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
v = datetime.now(ZoneInfo("Europe/Paris")).strftime("%Y%m%d-%H%M")
(racine / "VERSION").write_text(v + "\n", encoding="utf-8")
print(v)
