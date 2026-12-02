"""Mesures de qualité du code (taille des fichiers, longueur / complexité / paramètres des fonctions, exceptions avalées, couches).

Sert au test `tests/test_qualite.py` : un cliquet. `tests/qualite_base.json` liste ce qui dépasse déjà les seuils, avec sa valeur du jour ; le test échoue si
une de ces valeurs AUGMENTE ou si du nouveau code dépasse un seuil. Quand on simplifie du code, on relance `python tools/qualite.py --ecrire` pour
resserrer la liste (elle ne peut que rétrécir). Usage : `python tools/qualite.py` (affiche le bilan), `--ecrire` (réécrit la base)."""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
BASE = RACINE / "tests" / "qualite_base.json"
DOSSIERS = ("yacm_engine", "yacm_app", "tools", "PACKS", "APP.py")
SEUILS = {"lignes_fichier": 400, "lignes_fonction": 50, "parametres": 7, "complexite": 15}


def fichiers() -> list[Path]:
    out = []
    for d in DOSSIERS:
        p = RACINE / d
        out += [p] if p.is_file() else sorted(p.rglob("*.py"))
    return [f for f in out if "__pycache__" not in f.parts]


def complexite(n: ast.AST) -> int:
    c = 1
    for x in ast.walk(n):
        if isinstance(x, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.With, ast.IfExp, ast.comprehension, ast.Assert)):
            c += 1
        elif isinstance(x, ast.BoolOp):
            c += len(x.values) - 1
    return c


def _fonctions(arbre: ast.AST):
    """(nom qualifié, nœud) de chaque fonction, méthodes comprises."""
    def visite(n, prefixe):
        for e in ast.iter_child_nodes(n):
            if isinstance(e, (ast.FunctionDef, ast.AsyncFunctionDef)):
                q = f"{prefixe}{e.name}"
                yield q, e
                yield from visite(e, q + ".")
            elif isinstance(e, ast.ClassDef):
                yield from visite(e, f"{prefixe}{e.name}.")
    yield from visite(arbre, "")


def _avalees(arbre: ast.AST) -> int:
    """Nombre de `except …: pass` (l'erreur disparaît sans trace)."""
    return sum(1 for n in ast.walk(arbre) if isinstance(n, ast.ExceptHandler) and len(n.body) == 1 and isinstance(n.body[0], ast.Pass))


def _larges(arbre: ast.AST) -> int:
    return sum(1 for n in ast.walk(arbre) if isinstance(n, ast.ExceptHandler) and isinstance(n.type, ast.Name) and n.type.id in ("Exception", "BaseException"))


def mesurer() -> dict:
    """{"fichiers": {chemin: lignes}, "fonctions": {chemin::nom: [lignes, complexité, paramètres]}, "exceptions": {chemin: [larges, avalées]}, "couches": [violations]}"""
    res = {"fichiers": {}, "fonctions": {}, "exceptions": {}, "couches": []}
    for f in fichiers():
        rel = f.relative_to(RACINE).as_posix()
        texte = f.read_text(encoding="utf-8")
        arbre = ast.parse(texte)
        res["fichiers"][rel] = len(texte.splitlines())
        for q, n in _fonctions(arbre):
            a = n.args
            res["fonctions"][f"{rel}::{q}"] = [n.end_lineno - n.lineno + 1, complexite(n), len(a.args) + len(a.kwonlyargs)]
        res["exceptions"][rel] = [_larges(arbre), _avalees(arbre)]
        if rel.startswith("yacm_engine/") and "/noeuds/" not in rel:
            res["couches"] += [f"{rel} importe l'interface ({n.module or ''})" for n in ast.walk(arbre)
                               if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("yacm_app")]
    return res


def depassements(m: dict) -> dict:
    """Ce qui dépasse un seuil : la base de départ du cliquet."""
    s = SEUILS
    return {"fichiers": {k: v for k, v in m["fichiers"].items() if v > s["lignes_fichier"]},
            "fonctions": {k: v for k, v in m["fonctions"].items() if v[0] > s["lignes_fonction"] or v[1] > s["complexite"] or v[2] > s["parametres"]},
            "exceptions": {k: v for k, v in m["exceptions"].items() if v[0] or v[1]}}


def comparer(m: dict, base: dict) -> list[str]:
    """Violations du cliquet : valeur qui augmente, ou nouveau dépassement. Liste vide = tout va bien."""
    s, err = SEUILS, []
    for k, v in m["fichiers"].items():
        lim = base["fichiers"].get(k, s["lignes_fichier"])
        if v > lim:
            err.append(f"fichier trop long : {k} a {v} lignes (limite {lim})")
    for k, v in m["fonctions"].items():
        b = base["fonctions"].get(k, [s["lignes_fonction"], s["complexite"], s["parametres"]])
        for val, lim, nom in zip(v, b, ("lignes", "complexité", "paramètres")):
            if val > lim:
                err.append(f"fonction trop {'longue' if nom == 'lignes' else 'complexe' if nom == 'complexité' else 'chargée'} : {k} ({nom} : {val}, limite {lim})")
    for k, v in m["exceptions"].items():
        b = base["exceptions"].get(k, [0, 0])
        if v[0] > b[0]:
            err.append(f"`except Exception` en plus dans {k} ({v[0]}, limite {b[0]}) : attrapez l'erreur précise")
        if v[1] > b[1]:
            err.append(f"`except …: pass` en plus dans {k} ({v[1]}, limite {b[1]}) : journalisez au moins l'erreur")
    return err + m["couches"]


def lire_base() -> dict:
    return json.loads(BASE.read_text(encoding="utf-8"))


def main(argv: list[str]) -> int:
    m = mesurer()
    d = depassements(m)
    if "--ecrire" in argv:
        BASE.write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"base écrite : {len(d['fichiers'])} fichiers, {len(d['fonctions'])} fonctions, {len(d['exceptions'])} fichiers à exceptions")
        return 0
    print(f"fichiers > {SEUILS['lignes_fichier']} lignes : {len(d['fichiers'])} · fonctions hors seuils : {len(d['fonctions'])} · "
          f"except Exception : {sum(v[0] for v in m['exceptions'].values())} · except…pass : {sum(v[1] for v in m['exceptions'].values())}")
    erreurs = comparer(m, lire_base()) if BASE.exists() else ["base absente : python tools/qualite.py --ecrire"]
    print("\n".join(erreurs) or "cliquet respecté")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
