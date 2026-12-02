"""Modifier un type personnel : un seul endroit pour lire le type, l'écrire, garder une version de sécurité et recharger le pack."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

from .fichiers import _ecrire, _lire, dossier_de
from .versions import sauvegarder


class Modification:
    """Le type en cours de modification : `typ` (type.json lu), `g` (son graphe), `dossier`. Rien n'est écrit tant que le bloc `with` n'est pas fini sans erreur."""

    def __init__(self, pack, type_id: str):
        self.pack, self.type_id = pack, type_id
        self.dossier: Path = dossier_de(pack, type_id)
        self.typ: dict = _lire(self.dossier / "type.json")
        self.g: dict = self.typ["graphe"]
        self.ecrire = True              # `annuler()` : rien à écrire (le bloc n'a rien changé)
        self._styles = []

    def annuler(self) -> None:
        self.ecrire = False

    def sur_styles(self, fonction) -> None:
        """`fonction(style)` sera appliquée à chaque variante du type, après l'écriture du type ; elle renvoie False si elle n'a rien changé."""
        self._styles.append(fonction)

    def _appliquer_styles(self) -> None:
        for f in sorted((self.dossier / "styles").glob("*.json")):
            st = _lire(f)
            if any(fn(st) is not False for fn in self._styles):
                _ecrire(f, st)


@contextmanager
def modifier_type(pack, type_id: str, motif: str):
    """`with modifier_type(pack, id, "avant …") as m:` : le bloc change `m.g` ; à la fin sans erreur, une version de sécurité est faite, le type et ses variantes
    sont écrits, et le pack est rechargé. Une erreur dans le bloc n'écrit rien et ne fait pas de version."""
    m = Modification(pack, type_id)
    yield m
    if not m.ecrire:
        return
    sauvegarder(pack, type_id, motif)
    _ecrire(m.dossier / "type.json", m.typ)
    m._appliquer_styles()
    pack.reload()
