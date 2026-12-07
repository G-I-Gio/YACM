"""Lecture sûre de la section `export` de pack.json (profils, impression, nommage) et contrôle de sa forme.

Un pack venu d'ailleurs peut y mettre n'importe quoi (texte, liste, `Infinity` que JSON accepte) : les modules d'export lisent la section par ici
et retombent sur leurs valeurs par défaut ; le contrôleur du pack signale ce qui est ignoré."""
from __future__ import annotations

from .i18n import tr
from .nombres import fini


def section(pack, sous: str | None = None):
    """La section `export` du pack ou d'un manifeste (toujours un dict) ; avec `sous`, sa clé (`None` si absente)."""
    manifeste = pack if isinstance(pack, dict) else getattr(pack, "manifest", None)
    brut = (manifeste or {}).get("export")
    brut = brut if isinstance(brut, dict) else {}
    return brut.get(sous) if sous else brut


def _nombre_invalide(v) -> bool:
    return isinstance(v, float) and not fini(v)


def _non_finis(valeur, chemin: str):
    if _nombre_invalide(valeur):
        yield chemin
    elif isinstance(valeur, dict):
        for k, v in valeur.items():
            yield from _non_finis(v, f"{chemin}.{k}")
    elif isinstance(valeur, list):
        for i, v in enumerate(valeur):
            yield from _non_finis(v, f"{chemin}[{i}]")


def erreurs(manifest: dict) -> list[str]:
    """Problèmes de forme de `export` (la lecture les ignore déjà : ce sont des avertissements pour l'auteur du pack)."""
    brut = (manifest or {}).get("export")
    if brut is None:
        return []
    if not isinstance(brut, dict):
        return [tr("pack.json : « export » doit être un objet ; il est ignoré.")]
    out = []
    for cle, attendu, nom in (("profils", list, tr("une liste")), ("impression", dict, tr("un objet"))):
        if cle in brut and not isinstance(brut[cle], attendu):
            out.append(tr("pack.json : « export.{c} » doit être {n} ; il est ignoré.", c=cle, n=nom))
    if "profil_defaut" in brut and not isinstance(brut["profil_defaut"], str):
        out.append(tr("pack.json : « export.profil_defaut » doit être un identifiant (texte)."))
    for chemin in _non_finis(brut, "export"):
        out.append(tr("pack.json : « {c} » n'est pas un nombre valable (Infinity ou NaN) ; la valeur est ignorée.", c=chemin))
    return out
