"""Vie d'un type personnel : copie depuis un type du pack, suppression, migration de l'ancien format."""
from __future__ import annotations

import json
import shutil
import time
import logging
from pathlib import Path

from .analyse import dependances, styles_du_type
from .fichiers import DOSSIER, _copier_ressources, _ecrire, _identifiant_libre, dossier_de, empreinte, nettoyer, racine

_log = logging.getLogger("yacm")


# --------------------------------------------------------------------------- création
def dupliquer(pack, type_id: str, nom: str, slug: str, variante: str | None = None) -> str:
    """Copie le type `type_id` (graphe résolu, héritage compris) et ses styles — ou, avec `variante`, cette seule variante (et les styles propres qui en dérivent) —
    dans un dossier autonome de l'utilisateur ; renvoie l'identifiant du nouveau type. Les images et polices utilisées sont copiées dans ce dossier.
    La copie ne remplace jamais rien : son identifiant (`<nom>_<code>`) est toujours nouveau. Le pack est ensuite rechargé."""
    if pack.user is None:
        raise ValueError("pas de dossier utilisateur pour ce pack")
    if type_id not in pack.types:
        raise ValueError(f"type inconnu : {type_id}")
    nom = (nom or "").strip()
    if not nom:
        raise ValueError("le nom est obligatoire")
    if variante is not None and (variante not in pack.styles or pack.styles[variante].get("type") != type_id or not pack.styles[variante].get("variante")):
        raise ValueError(f"« {variante} » n'est pas une variante de {type_id}")
    source = pack.types[type_id]
    nid = _identifiant_libre(pack, slug)
    styles = styles_du_type(pack, type_id, None if variante is None else [variante])
    manifeste = pack.manifest
    t = nettoyer(source)
    for cle in ("herite", "abstrait", "menu", "perso"):
        t.pop(cle, None)
    t["id"], t["nom"] = nid, nom
    dep = dependances(pack, source, list(styles.values()))
    compat = {"mode": "pack", "packs": [pack.id]} if dep["noeuds_pack"] else {"mode": "tous", "packs": []}      # images et polices sont copiées : seul le code du pack lie encore
    t["perso"] = {"origine": {"pack": pack.id, "version": manifeste.get("version", ""), "type": type_id, "empreinte": empreinte(source), **({"variante": variante} if variante else {})},
                  "compatible": compat, "cree": time.strftime("%Y-%m-%d %H:%M")}
    renum = {sid: f"{nid}_{sid}" for sid in styles}
    dest = racine(pack) / nid
    try:
        _ecrire(dest / "type.json", t)
        for sid, st in styles.items():
            s = nettoyer(st)
            s["id"], s["type"] = renum[sid], nid
            if s.get("variante_de"):
                s["variante_de"] = renum.get(s["variante_de"], s["variante_de"])
            s["perso"] = {"origine": {"pack": pack.id, "style": sid, "empreinte": empreinte(st)}}
            _ecrire(dest / "styles" / f"{renum[sid]}.json", s)
        _copier_ressources(pack, dep, dest)
    except OSError:
        shutil.rmtree(dest, ignore_errors=True)            # tout ou rien : jamais une copie à moitié écrite
        raise
    pack.reload()
    return nid


def supprimer(pack, type_id: str) -> int:
    """Retire un type personnel (son dossier entier) ; renvoie le nombre de fichiers supprimés. Les cartes ne sont pas modifiées."""
    d = dossier_de(pack, type_id)
    if not d.is_dir() or racine(pack).resolve() not in d.resolve().parents:
        raise ValueError(f"dossier introuvable : {d}")
    n = sum(1 for f in d.rglob("*") if f.is_file())
    shutil.rmtree(d)
    pack.reload()
    return n


def migrer_anciens(user: Path) -> None:
    """Premier format (P7.T1) : `types/<id>.json` et `styles/<id>_….json` à plat → un dossier par type. Les identifiants ne changent pas (les cartes les citent)."""
    anciens = user / "types"
    if not anciens.is_dir():
        return
    for f in sorted(anciens.glob("*.json")):
        try:
            obj = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(obj, dict) or "perso" not in obj:
            continue
        tid = obj.get("id") or f.stem
        dest = user / DOSSIER / tid
        if dest.exists():
            continue
        (dest / "styles").mkdir(parents=True)
        shutil.move(str(f), str(dest / "type.json"))
        for s in sorted((user / "styles").glob("*.json")):
            try:
                st = json.loads(s.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(st, dict) and (st.get("type") == tid or str(st.get("id", "")).startswith(tid + "_")):
                shutil.move(str(s), str(dest / "styles" / s.name))
    try:
        anciens.rmdir()                                   # vide : on le retire
    except OSError as exc:
        _log.debug("dossier d'anciens types non vide, laissé en place : %s", exc)
