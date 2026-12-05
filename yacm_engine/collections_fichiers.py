"""Collections dans un fichier .yacmcard / .yacmdeck : ce qui voyage avec les cartes quand le pack est embarqué (voir `collections_pack` pour la lecture).

Pour chaque collection que lisent les types des cartes enregistrées :
  - un **instantané** `collections_fichier/<id>.json` : les entrées de l'utilisateur (ajoutées ou modifiées) et celles venues d'un autre fichier ;
  - leurs images ; en « minimal », aussi la définition `collections/<id>.json` et les images de toutes ses entrées (un fichier minimal ne contient que ce que les cartes utilisent) ;
  - jamais les écarts bruts de l'utilisateur (`collections_utilisateur/`) : ils restent chez lui."""
from __future__ import annotations

import json
from pathlib import Path

from .collections_pack import DOSSIER, DOSSIER_FICHIER, DOSSIER_UTILISATEUR


def collections_lues(pack, cards: list[dict]) -> list[str]:
    """Identifiants des collections du pack que lisent les types des cartes (`"options": "$collections.<id>"`)."""
    ids: set[str] = set()
    for t in {c.get("type") for c in cards}:
        for inst in ((pack.types.get(t) or {}).get("graphe") or {}).values():
            entrees = (inst.get("entrees") or {}) if isinstance(inst, dict) else {}
            ids |= {j.partition(".")[2].partition("#")[0] for j in [entrees.get("options")] if isinstance(j, str) and j.startswith("$collections.")}
            ids |= {ch["collection"] for m in (entrees.get("modeles") or {}).values() for li in m.get("lignes", []) for ch in li.get("champs", []) if ch.get("collection")}      # champs « symboles » d'un conteneur de blocs
    return sorted(i for i in ids if i in pack.collections_def)


def _a_emporter(o: dict) -> bool:
    return o.get("origine") in ("perso", "fichier") or bool(o.get("modifie"))


def _entree(o: dict) -> dict:
    e = {"valeur": o["valeur"], "libelle": o["libelle"]}
    if o.get("texte") not in (None, o["libelle"]):
        e["texte"] = o["texte"]
    if o.get("image"):
        e["image"] = o["image"]
    return e


def instantanes(pack, cards: list[dict]) -> dict[str, dict]:
    """{id: {"entrees": [...]}} pour les collections lues qui ont des entrées à emporter."""
    out = {}
    for cid in collections_lues(pack, cards):
        entrees = [_entree(o) for o in pack.collection(cid)["entrees"] if not o.get("libre") and _a_emporter(o)]
        if entrees:
            out[cid] = {"entrees": entrees}
    return out


def _images(pack, entrees: list[dict]) -> dict[str, Path]:
    out = {}
    for o in entrees:
        f = pack.abspath(o["image"]) if o.get("image") else None
        if f is not None and f.is_file():
            out[f"images/{o['image']}"] = f
    return out


def completer(pack, cards: list[dict], embarque: str, fichiers: dict[str, Path]) -> dict[str, str]:
    """Met `fichiers` ({chemin dans le zip sous « pack/ »: source}) en conformité (retire les anciens instantanés et les écarts bruts, ajoute images et définitions) ;
    renvoie les instantanés à écrire : {chemin dans le zip: texte JSON}."""
    for arc in [a for a in fichiers if a.startswith((DOSSIER_FICHIER + "/", DOSSIER_UTILISATEUR + "/"))]:
        del fichiers[arc]
    snaps = instantanes(pack, cards)
    for cid in collections_lues(pack, cards):
        entrees = pack.collection(cid)["entrees"]
        if embarque == "minimal":
            definition = Path(pack.dir) / DOSSIER / f"{cid}.json"
            if definition.is_file():
                fichiers[f"{DOSSIER}/{cid}.json"] = definition
            fichiers.update(_images(pack, [o for o in entrees if not o.get("libre")]))
        else:
            fichiers.update(_images(pack, [o for o in entrees if not o.get("libre") and _a_emporter(o)]))
    return {f"{DOSSIER_FICHIER}/{cid}.json": json.dumps(s, ensure_ascii=False, indent=2) for cid, s in snaps.items()}
