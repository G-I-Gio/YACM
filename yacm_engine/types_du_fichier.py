"""Importer dans vos types un type personnel embarqué dans un fichier .yacmcard / .yacmdeck (celui d'un autre ordinateur).

Le type est reconstitué en archive `.yacmtype` (type, variantes, images et polices que le pack installé n'a pas) puis importé comme n'importe quel type partagé :
identifiant d'origine gardé s'il est libre (les cartes du fichier retrouvent leur type), jamais de remplacement. Une collection que le type lit et que le pack installé n'a pas
est recréée depuis le fichier (définition, entrées et images qu'il emporte) quand le pack est modifiable (pack installé par l'utilisateur) ; sinon l'import est refusé avec la raison."""
from __future__ import annotations

import json
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

from . import json_sur
from . import collections_auteur as ca
from . import collections_pack as cp
from . import fichiers
from . import types_perso as tp
from .pack import IMG_EXTS
from .types_perso.archive import FORMAT_TYPE

ENTRANTS = ("images/", "polices/")                                   # ce que le fichier embarque et que le type peut avoir besoin d'emporter
COLLECTIONS_PLUS = "COLLECTIONS/"                                    # entrées de collections (instantanés du fichier) : gérées par les collections, pas par le type


def _collections_lues(type_json: dict) -> set[str]:
    jetons = {i["entrees"]["options"] for i in type_json.get("graphe", {}).values() if isinstance(i, dict) and isinstance((i.get("entrees") or {}).get("options"), str)}
    return {j.partition(".")[2].partition("#")[0] for j in jetons if j.startswith("$collections.")}


def _image_de_collection(rel, cid: str) -> bool:
    """`rel` est bien `COLLECTIONS/<cid>/<nom>` (une image), sans « .. » ni chemin absolu."""
    p = PurePosixPath(str(rel))
    return len(p.parts) == 3 and p.parts[:2] == (cp.DOSSIER_IMAGES, cid) and ".." not in p.parts and not p.is_absolute() and p.suffix.lower() in IMG_EXTS


def _entrees_du_fichier(zf: zipfile.ZipFile, pack, cid: str) -> list[dict]:
    """Les entrées que le fichier emporte pour la collection (instantané `collections_fichier/<id>.json`), avec leurs images copiées dans le pack."""
    nom = f"pack/{cp.DOSSIER_FICHIER}/{cid}.json"
    if nom not in zf.namelist():
        return []
    entrees = []
    for e in json_sur.loads(zf.read(nom).decode("utf-8")).get("entrees", []):
        rel = e.get("image")
        if rel and not _image_de_collection(rel, cid):                  # un chemin qui sort du dossier de la collection n'est jamais suivi
            e = {k: v for k, v in e.items() if k != "image"}
            rel = None
        source = f"pack/images/{rel}" if rel else None
        if source and source in zf.namelist():
            cible = Path(pack.dir) / "images" / rel
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(zf.read(source))
        elif rel:
            e = {k: v for k, v in e.items() if k != "image"}
        entrees.append(e)
    return entrees


def _recreer_collections(zf: zipfile.ZipFile, pack, type_json: dict) -> None:
    """Les collections que le type lit et que le pack n'a pas, recréées depuis le fichier (définition, entrées et images emportées) si on peut écrire dans le pack."""
    for cid in sorted(_collections_lues(type_json) - set(pack.collections_def)):
        nom = f"pack/{cp.DOSSIER}/{cid}.json"
        if nom in zf.namelist() and ca.modifiable(pack):
            definition = json_sur.loads(zf.read(nom).decode("utf-8"))
            definition["entrees"] = list(definition.get("entrees") or []) + _entrees_du_fichier(zf, pack, cid)
            ca._ecrire(pack, cid, definition)


def _archive(zf: zipfile.ZipFile, pack, tid: str, dest: Path) -> Path:
    t = json_sur.loads(zf.read(f"pack/types/{tid}.json").decode("utf-8"))
    chemin = dest / f"{tid}{tp.EXT_TYPE}"
    manifeste = {"format": FORMAT_TYPE, "id": tid, "nom": t.get("nom", tid), "pack": pack.id, "pack_version": pack.manifest.get("version", ""),
                 "exporte": time.strftime("%Y-%m-%d %H:%M")}
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("yacm_type.json", json.dumps(manifeste, ensure_ascii=False))
        out.writestr("type/type.json", json.dumps(t, ensure_ascii=False, indent=2))
        for n in zf.namelist():
            rel = n[len("pack/"):] if n.startswith("pack/") else ""
            if rel.startswith("styles/") and rel.endswith(".json") and json_sur.loads(zf.read(n).decode("utf-8")).get("type") == tid:
                out.writestr("type/" + rel, zf.read(n))
            elif rel.startswith(ENTRANTS) and not rel.endswith("/") and not rel[rel.index("/") + 1:].startswith(COLLECTIONS_PLUS) and not (Path(pack.dir) / rel).is_file():
                out.writestr("type/" + rel, zf.read(n))
    return chemin


def importer_types(path, pack, ids: list[str]) -> list[str]:
    """Importe les types `ids` du fichier dans les types personnels de `pack` ; renvoie leurs identifiants (ValueError avec la raison si l'un ne peut pas servir ici)."""
    with zipfile.ZipFile(path) as zf, tempfile.TemporaryDirectory() as tmp:
        fichiers.check_zip_limits(zf)                                   # archive démesurée refusée avant de rien lire
        for tid in ids:
            _recreer_collections(zf, pack, json_sur.loads(zf.read(f"pack/types/{tid}.json").decode("utf-8")))
        return [tp.importer(pack, _archive(zf, pack, tid, Path(tmp))) for tid in ids]
