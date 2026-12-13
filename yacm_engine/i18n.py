"""Langues : fichiers JSON dans LANG/ (DATA fournit, USERDATA complète ou remplace).

Les clés sont les textes français d'origine (`tr("Enregistrer")`). Un fichier de langue ne contient donc que les
traductions ; ce qui n'est pas traduit reste en français. Les textes à variables utilisent {nom} : `tr("{n} cartes", n=3)`.
"""
from __future__ import annotations

import atexit
import json
import os
from pathlib import Path

_lang = "fr"
_table: dict[str, str] = {}
_audit: set[str] | None = None          # relevé des textes réellement demandés à tr() (YACM_TR_AUDIT=<fichier>, voir tools/langues.py --releve)


def tr(text: str, **kw) -> str:
    if _audit is not None and isinstance(text, str):
        _audit.add(text)
    s = _table.get(text) or text
    if kw:
        try:
            return s.format(**kw)
        except (KeyError, IndexError, ValueError):
            return text.format(**kw)
    return s


def tr_modele(modele: str, nom: str) -> str:
    """Traduit un libellé « … – {nom} » : le texte déjà connu pour cet élément s'il existe, sinon le modèle, avec le nom (traduit) mis à sa place."""
    connu = _table.get(modele.replace("{nom}", nom))
    return connu or tr(modele, nom=nom)


def tr_marque(text: str) -> str:
    """Traduit un texte déclaré avec `N_()` dans une table de libellés (le texte n'est pas écrit à l'endroit de l'appel)."""
    if _audit is not None:
        _audit.add(text)
    return _table.get(text) or text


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


def etat(dirs: list[Path], code: str) -> str:
    """État d'une langue d'interface : `_etat` de son fichier LANG (« complete » pour le français et sans mention)."""
    if code == "fr":
        return "complete"
    for d in reversed(dirs):
        f = Path(d) / f"{code}.json"
        if f.exists() and _read(f).get("_etat"):
            return _read(f)["_etat"]
    return "complete"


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


def _ecrire_releve(chemin: str) -> None:
    """Ajoute au fichier une ligne JSON : les textes passés à tr() pendant ce processus (un script de test, une session)."""
    with open(chemin, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(sorted(_audit or ()), ensure_ascii=False) + "\n")


if os.environ.get("YACM_TR_AUDIT"):
    _audit = set()
    atexit.register(_ecrire_releve, os.environ["YACM_TR_AUDIT"])
