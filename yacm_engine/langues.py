"""Langue des cartes : les textes imprimés sur une carte (titres fixes, libellés de stats, phrases d'un type…) suivent la langue de la carte,
qui peut différer de celle de l'interface.

Ces textes sont des données du type (entrées des nœuds). Le français est la langue d'origine : une carte sans `langue`, ou en « fr »,
se rend exactement comme avant. Pour une autre langue, le rendu travaille sur une copie du type dont les textes sont remplacés d'après la
section `cartes` de `LANG/<code>.json` du pack (puis de l'utilisateur) : { "texte français": "texte traduit" }. Un texte sans traduction reste en français.
Ce qui est saisi sur la carte elle-même n'est jamais traduit.

Le pack déclare les langues qu'il fournit dans `pack.json` : "langues": [{"code": "en", "nom": "English", "etat": "complete" | "partielle" | "a_relire"}].
"""
from __future__ import annotations

import json
from pathlib import Path

SOURCE = "fr"
ETATS = ("complete", "partielle", "a_relire")


def declarees(manifest: dict, dossiers: list[Path]) -> list[dict]:
    """[{code, nom, etat}] des langues de carte du pack, le français d'abord. Sans déclaration dans pack.json, on retient les fichiers LANG qui ont une section `cartes`."""
    res = [{"code": SOURCE, "nom": "Français", "etat": "complete"}]
    vus = {SOURCE}
    for e in manifest.get("langues") or []:
        code = str((e or {}).get("code") or "").strip()
        if code and code not in vus:
            vus.add(code)
            res.append({"code": code, "nom": e.get("nom") or code, "etat": e.get("etat") if e.get("etat") in ETATS else "partielle"})
    if not manifest.get("langues"):
        for d in dossiers:
            for f in sorted(Path(d).glob("*.json")):
                obj = _lire(f)
                if obj.get("cartes") and f.stem not in vus:
                    vus.add(f.stem)
                    res.append({"code": f.stem, "nom": obj.get("_nom") or f.stem, "etat": "partielle"})
    return res


def table_cartes(dossiers: list[Path], code: str) -> dict[str, str]:
    """Section `cartes` des fichiers `<code>.json` des dossiers LANG, par priorité croissante (le dernier l'emporte). Valeurs vides ignorées."""
    table: dict[str, str] = {}
    for d in dossiers:
        f = Path(d) / f"{code}.json"
        if f.exists():
            table.update({k: v for k, v in (_lire(f).get("cartes") or {}).items() if isinstance(v, str) and v})
    return table


def traduire_valeur(v, table: dict[str, str]):
    """Copie de `v` où chaque texte égal (en entier) à une clé de `table` est remplacé ; les clés des dictionnaires ne changent pas."""
    if isinstance(v, str):
        return table.get(v, v)
    if isinstance(v, list):
        return [traduire_valeur(x, table) for x in v]
    if isinstance(v, dict):
        return {k: traduire_valeur(x, table) for k, x in v.items()}
    return v


def type_traduit(t: dict, table: dict[str, str]) -> dict:
    """Copie du type dont le graphe est traduit (le reste du type est partagé tel quel)."""
    if not table or "graphe" not in t:
        return t
    return {**t, "graphe": traduire_valeur(t["graphe"], table)}


_cache: dict[tuple, dict] = {}


def _lire(path: Path) -> dict:
    """Fichier de langue (JSON), relu seulement s'il a changé : le rendu d'un deck appelle ceci pour chaque carte."""
    try:
        st = Path(path).stat()
        cle = (str(path), st.st_mtime_ns, st.st_size)
        if cle not in _cache:
            obj = json.loads(Path(path).read_text(encoding="utf-8"))
            _cache[cle] = obj if isinstance(obj, dict) else {}
        return _cache[cle]
    except (OSError, ValueError):
        return {}


class LanguesPack:
    """Langue des cartes d'un pack (mixin de `Pack` : utilise `dir`, `user` et `manifest`)."""

    def dossiers_lang(self) -> list[Path]:
        return [self.dir / "LANG"] + ([self.user / "LANG"] if self.user else [])

    def langues(self) -> list[dict]:
        """Langues de carte que le pack fournit : [{code, nom, etat}], le français d'abord."""
        return declarees(self.manifest, self.dossiers_lang())

    def fournit(self, code: str | None) -> bool:
        return not code or code in {e["code"] for e in self.langues()}

    def table_carte(self, code: str | None) -> dict[str, str]:
        """Textes de carte traduits pour `code` ({} pour le français ou une langue que le pack ne fournit pas)."""
        if not code or code == SOURCE or not self.fournit(code):
            return {}
        return table_cartes(self.dossiers_lang(), code)

    def pour_langue(self, card: dict, t: dict) -> tuple[dict, dict]:
        """(carte, type, table) prêts à être rendus dans la langue de la carte : les textes standard du type et ceux que la carte en a repris à sa
        création (titres fixes des styles, libellés…) sont traduits (les valeurs par défaut des nœuds le sont à la lecture, voir `Root.traduction`).
        Ce qui est saisi librement n'est jamais touché. Français, ou langue que le pack ne fournit pas : tout revient tel quel."""
        table = self.table_carte(card.get("langue"))
        if not table:
            return card, t
        return {**card, "valeurs": traduire_valeur(card.get("valeurs") or {}, table)}, type_traduit(t, table)
