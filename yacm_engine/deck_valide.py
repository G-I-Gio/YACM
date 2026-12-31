"""Remise en forme des sections « grille » et « export » d'un deck.json lu depuis un fichier (un deck reçu ou modifié à la main peut y mettre
n'importe quoi). Une valeur de mauvais type ou hors bornes est remplacée par celle du deck neuf ; rien d'autre n'est touché."""
from __future__ import annotations

from . import profils_pdf as P, reglages_impression as R
from .nombres import fini

LIGNES_MIN, LIGNES_MAX = 1, 30         # mêmes bornes que la fenêtre d'export
ECHELLES = (1.0, 2.0)


def _entier(v, defaut: int, mini: int, maxi: int) -> int:
    return max(mini, min(maxi, int(v))) if fini(v) else defaut


def _texte(v, defaut=""):
    return v if isinstance(v, str) else defaut


def _couleur(v, defaut: str) -> str:
    return v if isinstance(v, str) and v.startswith("#") and len(v) in (4, 7, 9) else defaut


def _logique(v, defaut: bool) -> bool:
    return v if isinstance(v, bool) else defaut


def _grille(deck: dict, defaut: dict) -> dict:
    g0 = defaut.get("grille") or {}
    g = deck.get("grille") if isinstance(deck.get("grille"), dict) else {}
    grille = dict(g)
    grille["lignes"] = _entier(g.get("lignes"), g0.get("lignes", 7), LIGNES_MIN, LIGNES_MAX)
    grille["colonnes"] = _entier(g.get("colonnes"), g0.get("colonnes", 10), LIGNES_MIN, LIGNES_MAX)
    grille["fond"] = _couleur(g.get("fond"), g0.get("fond", "#000000"))
    grille["limite_tts"] = _logique(g.get("limite_tts"), g0.get("limite_tts", True))
    grille["planches_multiples"] = _logique(g.get("planches_multiples"), g0.get("planches_multiples", True))
    if "profil" in grille and not isinstance(grille["profil"], str):
        del grille["profil"]
    return grille


def _export(deck: dict) -> dict:
    e = deck.get("export") if isinstance(deck.get("export"), dict) else {}
    export = dict(e)
    for cle, defaut in (("carte", True), ("individuels", False), ("planche", True)):
        if cle in export:
            export[cle] = _logique(export[cle], defaut)
    if "echelle" in export:
        export["echelle"] = export["echelle"] if export["echelle"] in ECHELLES else 1.0
    for cle in ("nom_planche", "dossier"):
        if cle in export:
            export[cle] = _texte(export[cle])
    if "nommage" in export and not isinstance(export["nommage"], str):
        del export["nommage"]
    return export


def _impression(deck: dict) -> dict:
    """Section « impression » du deck : les quantités par carte y sont déjà (autres clés conservées telles quelles) ; la mémoire des profils est remise
    en forme : `reglages` (à plat, seulement les clés de profil, valides) et `origines` (section -> identifiant du profil appliqué)."""
    brut = deck.get("impression") if isinstance(deck.get("impression"), dict) else {}
    out = dict(brut)
    if "quantites" in brut and not isinstance(brut["quantites"], dict):
        del out["quantites"]                                   # (les valeurs, elles, sont filtrées à la lecture : `dos_impression.quantites`)
    if "reglages" in brut or "origines" in brut:
        origines = brut.get("origines") if isinstance(brut.get("origines"), dict) else {}
        out["reglages"] = {k: v for k, v in R.nettoyer(brut.get("reglages")).items() if k in R.SECTION_DE}
        out["origines"] = {s: i for s, i in origines.items() if s in R.SECTIONS and isinstance(i, str) and i}
    if "profils" in brut:
        out["profils"] = P.embarques(brut["profils"])
    return out


def normaliser(deck: dict, defaut: dict) -> dict:
    """`deck` avec « grille », « export » et « impression » de la forme attendue (`defaut` : « grille » d'un deck neuf). « export » et « impression »
    ne sont ajoutés que s'ils existaient."""
    out = {**deck, "grille": _grille(deck, defaut)}
    if "export" in deck:
        out["export"] = _export(deck)
    if "impression" in deck:
        out["impression"] = _impression(deck)
    return out


def purger_cartes(deck: dict, noms) -> dict:
    """`deck` sans aucune référence à une carte qui n'existe plus : l'ordre et les quantités d'impression ne gardent que les fichiers de `noms`.
    Les autres clés sont conservées telles quelles. Un deck déjà propre est renvoyé égal (même contenu)."""
    noms = set(noms)
    out = dict(deck)
    ordre = deck.get("ordre")
    if isinstance(ordre, list):
        out["ordre"] = [n for n in dict.fromkeys(n for n in ordre if isinstance(n, str)) if n in noms]       # une entrée qui n'est pas un nom (deck.json abîmé) disparaît
    imp = deck.get("impression")
    if isinstance(imp, dict) and isinstance(imp.get("quantites"), dict):
        quant = {n: q for n, q in imp["quantites"].items() if n in noms}
        imp = {k: v for k, v in imp.items() if k != "quantites"}
        if quant:
            imp["quantites"] = quant
        out["impression"] = imp
        if not imp:
            del out["impression"]
    return out
