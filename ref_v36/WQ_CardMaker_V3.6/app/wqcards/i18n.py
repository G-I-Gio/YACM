"""Langues : fichiers JSON dans LANG/ (DATA fournit, USERDATA complète ou remplace).

Les clés sont les textes français d'origine (`tr("Enregistrer")`). Un fichier de langue ne contient donc que les
traductions ; ce qui n'est pas traduit reste en français. Les textes à variables utilisent {nom} : `tr("{n} cartes", n=3)`.
"""
from __future__ import annotations

import json
from pathlib import Path

_lang = "fr"
_table: dict[str, str] = {}


def tr(text: str, **kw) -> str:
    s = _table.get(text) or text
    if kw:
        try:
            return s.format(**kw)
        except (KeyError, IndexError, ValueError):
            return text.format(**kw)
    return s


def N_(text: str) -> str:
    """Marque un texte à traduire sans le traduire tout de suite (données déclarées avant le choix de la langue)."""
    return text


def current() -> str:
    return _lang


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def languages(dirs: list[Path]) -> list[tuple[str, str]]:
    """[(code, nom affiché)] trouvés dans les dossiers LANG."""
    found: dict[str, str] = {"fr": "Français"}
    for d in dirs:
        for f in sorted(Path(d).glob("*.json")):
            obj = _read(f)
            found[obj.get("_code", f.stem)] = obj.get("_nom", f.stem)
    return list(found.items())


def setup(dirs: list[Path], code: str = "fr") -> None:
    """dirs : dossiers LANG par ordre de priorité croissante (le dernier l'emporte)."""
    global _lang, _table
    _lang, _table = code, {}
    for d in dirs:
        f = Path(d) / f"{code}.json"
        if f.exists():
            _table.update({k: v for k, v in _read(f).get("textes", {}).items() if v})


def dname(obj: dict, key: str = "nom") -> str:
    """Nom d'une donnée (style, dégradé, classe…) : `noms: {en: …}` facultatif dans son JSON."""
    return (obj.get("noms") or {}).get(_lang) or tr(obj.get(key, obj.get("id", "")))


def install_qt(app, code: str) -> list:
    """Traductions fournies avec Qt (boutons OK / Annuler, sélecteur de couleur, explorateur de fichiers…)."""
    from PySide6.QtCore import QLibraryInfo, QTranslator
    path = QLibraryInfo.path(QLibraryInfo.TranslationsPath)
    keep = []
    for name in ("qtbase", "qt"):
        t = QTranslator(app)
        if t.load(f"{name}_{code}", path):
            app.installTranslator(t)
            keep.append(t)
    return keep
