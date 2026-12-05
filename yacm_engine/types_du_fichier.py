"""Importer dans vos types un type personnel embarqué dans un fichier .yacmcard / .yacmdeck (celui d'un autre ordinateur).

Le type est reconstitué en archive `.yacmtype` (type, variantes, images et polices que le pack installé n'a pas) puis importé comme n'importe quel type partagé :
identifiant d'origine gardé s'il est libre (les cartes du fichier retrouvent leur type), jamais de remplacement. Une collection que le type lit et que le pack installé n'a pas
est recréée depuis la définition du fichier quand le pack est modifiable (pack installé par l'utilisateur) ; sinon l'import est refusé avec la raison."""
from __future__ import annotations

import json
import tempfile
import time
import zipfile
from pathlib import Path

from . import collections_auteur as ca
from . import collections_pack as cp
from . import types_perso as tp
from .types_perso.archive import FORMAT_TYPE

ENTRANTS = ("images/", "polices/")                                   # ce que le fichier embarque et que le type peut avoir besoin d'emporter
COLLECTIONS_PLUS = "COLLECTIONS/"                                    # entrées de collections (instantanés du fichier) : gérées par les collections, pas par le type


def _collections_lues(type_json: dict) -> set[str]:
    jetons = {i["entrees"]["options"] for i in type_json.get("graphe", {}).values() if isinstance(i, dict) and isinstance((i.get("entrees") or {}).get("options"), str)}
    return {j.partition(".")[2].partition("#")[0] for j in jetons if j.startswith("$collections.")}


def _recreer_collections(zf: zipfile.ZipFile, pack, type_json: dict) -> None:
    """Les définitions de collections que le type lit et que le pack n'a pas, copiées depuis le fichier dans le pack (si on peut y écrire)."""
    for cid in sorted(_collections_lues(type_json) - set(pack.collections_def)):
        nom = f"pack/{cp.DOSSIER}/{cid}.json"
        if nom in zf.namelist() and ca.modifiable(pack):
            ca._ecrire(pack, cid, json.loads(zf.read(nom).decode("utf-8")))


def _archive(zf: zipfile.ZipFile, pack, tid: str, dest: Path) -> Path:
    t = json.loads(zf.read(f"pack/types/{tid}.json").decode("utf-8"))
    chemin = dest / f"{tid}{tp.EXT_TYPE}"
    manifeste = {"format": FORMAT_TYPE, "id": tid, "nom": t.get("nom", tid), "pack": pack.id, "pack_version": pack.manifest.get("version", ""),
                 "exporte": time.strftime("%Y-%m-%d %H:%M")}
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("yacm_type.json", json.dumps(manifeste, ensure_ascii=False))
        out.writestr("type/type.json", json.dumps(t, ensure_ascii=False, indent=2))
        for n in zf.namelist():
            rel = n[len("pack/"):] if n.startswith("pack/") else ""
            if rel.startswith("styles/") and rel.endswith(".json") and json.loads(zf.read(n).decode("utf-8")).get("type") == tid:
                out.writestr("type/" + rel, zf.read(n))
            elif rel.startswith(ENTRANTS) and not rel.endswith("/") and not rel[rel.index("/") + 1:].startswith(COLLECTIONS_PLUS) and not (Path(pack.dir) / rel).is_file():
                out.writestr("type/" + rel, zf.read(n))
    return chemin


def importer_types(path, pack, ids: list[str]) -> list[str]:
    """Importe les types `ids` du fichier dans les types personnels de `pack` ; renvoie leurs identifiants (ValueError avec la raison si l'un ne peut pas servir ici)."""
    with zipfile.ZipFile(path) as zf, tempfile.TemporaryDirectory() as tmp:
        for tid in ids:
            _recreer_collections(zf, pack, json.loads(zf.read(f"pack/types/{tid}.json").decode("utf-8")))
        return [tp.importer(pack, _archive(zf, pack, tid, Path(tmp))) for tid in ids]
