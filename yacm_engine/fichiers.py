"""Fichiers .yacmcard (une carte) et .yacmdeck (un deck) : conteneurs zip, avec ou sans le pack embarqué (aucune dépendance à Qt).

    contenu.json   {"format": 4, "genre": "carte" | "deck", "pack": {"id", "version", "nom"}, "embarque": "aucun" | "complet" | "minimal",
                    "carte": {…}}                        pour une carte
                   {…, "deck": {nom, ordre, grille, …}, "cartes": {"nom.yacmcard": {…}, …}}      pour un deck
    pack/…         copie du pack (même arborescence qu'un dossier de pack), si demandé

Embarqué « complet » : tout le pack + les ajouts de l'utilisateur (images, styles, dégradés, mentions, polices) → édition totale.
Embarqué « minimal » : ce que les cartes du fichier utilisent (types, style d'origine, nœuds du pack, images, polices, tables)
→ ouverture et rendu identiques, mais pas de création d'autres types de cartes.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import zipfile
from pathlib import Path

from . import changement_format, collections_fichiers, json_sur, migrations
from .noms_portables import NOMS_RESERVES, chemin_admis

SAFE_ID = re.compile(r"[A-Za-z0-9_\-]{1,64}")
SAFE_VERSION = re.compile(r"[A-Za-z0-9_.+\-]{0,32}")
MAX_JSON = 64 * 1024 * 1024            # contenu.json décompressé
MAX_FILE = 200 * 1024 * 1024           # un fichier d'une archive
MAX_TOTAL = 400 * 1024 * 1024          # une archive décompressée (un pack complet avec ses images fait quelques dizaines de Mo)
MAX_ENTRIES = 20000


def safe_id(value) -> bool:
    """Identifiant de pack utilisable comme nom de dossier (aucun séparateur, « .. » ni espace)."""
    return isinstance(value, str) and SAFE_ID.fullmatch(value) is not None


def safe_version(value) -> bool:
    return isinstance(value, str) and SAFE_VERSION.fullmatch(value) is not None


def check_zip_limits(zf: zipfile.ZipFile) -> None:
    """Refuse les archives « bombes » (taille décompressée ou nombre d'entrées démesurés) avant d'extraire quoi que ce soit."""
    infos = zf.infolist()
    if len(infos) > MAX_ENTRIES or sum(i.file_size for i in infos) > MAX_TOTAL or any(i.file_size > MAX_FILE for i in infos):
        raise FichierInvalide("archive démesurée (taille décompressée ou nombre de fichiers hors limites)")

from .parents import avec_parents_de_style, avec_parents_de_type

FORMAT = 4
FORMAT_MINIMAL = 4                                   # plus ancien : abandonné (le format V3 n'existe plus)
ETAPES: dict = {}                                     # {n: fonction} : fait passer le contenu d'un fichier du format n au format n+1 (voir migrations.py)
EXT_CARTE, EXT_DECK = ".yacmcard", ".yacmdeck"
EXTS_CARTE = (EXT_CARTE,)
EXTS_DECK = (EXT_DECK,)
CONTENU = "contenu.json"
EMBARQUES = ("aucun", "complet", "minimal")


class FichierInvalide(ValueError):
    pass


def est_conteneur(path) -> bool:
    return zipfile.is_zipfile(path)


# --------------------------------------------------------------------------- sélection des fichiers du pack
def _walk_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _walk_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_strings(v)


def _files_under(base: Path | None, sub: str | None = None):
    root = base / sub if (base is not None and sub) else base
    if root is None or not root.is_dir():
        return
    for p in sorted(root.rglob("*")):
        parts = p.relative_to(root).parts
        if p.is_file() and not any(x.startswith(".") or x == "__pycache__" for x in parts) and p.suffix != ".pyc":      # ni fichiers cachés ni code compilé
            yield p


def _walk_dicts(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk_dicts(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_dicts(v)


def _cle_degrade(d: dict):
    """Empreinte des repères d'un dégradé (position, couleur), ou None si le dégradé est mal formé."""
    try:
        return tuple((round(float(st["pos"]), 3), str(st["couleur"]).lower()) for st in sorted(d["stops"], key=lambda st: st["pos"]))
    except (KeyError, TypeError, ValueError):
        return None


def pack_files(pack, embarque: str, cards: list[dict]) -> dict[str, Path]:
    """{chemin dans le zip (sous « pack/ »): fichier source} pour le niveau d'embarquement demandé."""
    out: dict[str, Path] = {}

    def add(src: Path, base: Path, rel_prefix: str = ""):
        rel = src.relative_to(base).as_posix()
        if rel.startswith(("exemples/", "extensions/", "types_perso/", "versions_types/")):   # decks d'exemple, extensions et versions de sécurité restent chez vous : ils ne voyagent jamais dans un fichier
            return
        out[(rel_prefix + rel)] = src

    perso = getattr(pack, "types_perso", {})

    def ajouter_perso(tid: str):
        """Un type personnel (dossier autonome) voyage comme un type ordinaire : `types/<id>.json`, ses styles, ses images et polices."""
        d = Path(perso[tid]["dossier"])
        out[f"types/{tid}.json"] = d / "type.json"
        for f in _files_under(d, "styles"):
            out[f"styles/{f.name}"] = f

    bases = [(pack.dir, False)] + ([(pack.user, True)] if pack.user is not None else []) + [(l, True) for l in reversed(getattr(pack, "layers", []))]
    if embarque == "complet":
        for base, _user in bases:                      # le pack, puis les ajouts de l'utilisateur (qui l'emportent)
            for p in _files_under(base):
                add(p, base)
        for tid, info in perso.items():
            ajouter_perso(tid)
            for sub in ("images", "polices"):
                for f in _files_under(Path(info["dossier"]), sub):
                    add(f, Path(info["dossier"]))
        return out
    # --- minimal
    used_types = {c.get("type") for c in cards}
    used_styles = {(c.get("style_origine") or {}).get("id") for c in cards} | {c.get("variante") for c in cards}
    used_styles = avec_parents_de_style(pack, used_styles)
    used_types = avec_parents_de_type(pack, used_types)
    perso_utilises = [t for t in used_types if t in perso and perso[t]["etat"] == "ok"]
    for tid in perso_utilises:
        ajouter_perso(tid)
        bases.append((Path(perso[tid]["dossier"]), True))
    used_nodes = {inst["noeud"] for t in used_types if t in pack.types for inst in pack.types[t]["graphe"].values()}
    todo = list(used_nodes)                            # un nœud peut en réutiliser d'autres (« depend » dans noeud.json)
    while todo:
        n = pack.nodes.get(todo.pop())
        for dep in (n.spec.get("depend") or []) if n else []:
            if dep not in used_nodes:
                used_nodes.add(dep)
                todo.append(dep)
    for base, _user in bases:
        for name in ("pack.json",):
            if (base / name).exists():
                add(base / name, base)
        for sub, wanted in (("types", used_types), ("styles", used_styles)):
            for p in _files_under(base, sub):
                if p.stem in wanted or (p.suffix == ".json" and _json_id(p) in wanted):
                    add(p, base)
        for nid in used_nodes:
            for p in _files_under(base, f"noeuds/{nid}"):
                add(p, base)
        for sub in ("tables", "polices", "LANG"):
            for p in _files_under(base, sub):
                add(p, base)
    # images citées par les cartes, les types et les styles retenus
    strings: set[str] = set()
    for c in cards:
        strings.update(_walk_strings(c))
    for t in used_types:
        strings.update(_walk_strings(pack.types.get(t, {})))
    for nid in used_nodes:                             # images par défaut déclarées dans les nœuds
        if nid in pack.nodes:
            strings.update(_walk_strings(pack.nodes[nid].spec))
    for s in used_styles:
        strings.update(_walk_strings(pack.styles.get(s, {})))
    for rel in strings:
        if len(rel) > 200 or "\n" in rel or "\0" in rel:      # un texte long n'est pas un chemin d'image (et dépasserait la limite des noms de fichier)
            continue
        for base, _user in bases:
            f = base / "images" / rel
            try:
                if "." in Path(rel).name and f.is_file():
                    add(f, base)
            except (OSError, ValueError):
                continue
    # dégradés de l'utilisateur ou du fichier d'origine utilisés par les cartes (les cartes portent leurs repères ; la bibliothèque voyage avec elles)
    utilises = {_cle_degrade(d) for c in cards for d in _walk_dicts(c) if d.get("type") == "degrade" and isinstance(d.get("stops"), list)}
    utilises.discard(None)
    for base, user in bases:
        if not user:
            continue
        for p in _files_under(base, "degrades"):
            if p.suffix == ".json":
                try:
                    if _cle_degrade(json_sur.loads(p.read_text(encoding="utf-8"))) in utilises:
                        add(p, base)
                except Exception:
                    continue
    return out


def _json_id(p: Path):
    try:
        return json_sur.loads(p.read_text(encoding="utf-8")).get("id")
    except Exception:
        return None


# --------------------------------------------------------------------------- écriture
def _info(pack) -> dict:
    return {"id": pack.id, "version": pack.manifest.get("version", ""), "nom": pack.nom}


def _write(path, contenu: dict, pack, embarque: str, cards: list[dict]) -> None:
    if embarque not in EMBARQUES:
        raise FichierInvalide(f"embarquement inconnu : {embarque}")
    contenu = {"format": FORMAT, **contenu, "pack": _info(pack), "embarque": embarque}
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "wb") as fh:
        with zipfile.ZipFile(fh, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(CONTENU, json.dumps(contenu, ensure_ascii=False, indent=2))
            if embarque != "aucun":
                fichiers = pack_files(pack, embarque, cards)
                instantanes = collections_fichiers.completer(pack, cards, embarque, fichiers)          # les collections que lisent les cartes voyagent avec elles
                for arc, src in fichiers.items():
                    zf.write(src, "pack/" + arc)
                for arc, texte in instantanes.items():
                    zf.writestr("pack/" + arc, texte)
        fh.flush()
        try:
            os.fsync(fh.fileno())                              # coupure brutale : le fichier est sur le disque avant le remplacement
        except OSError:
            pass
    ancien = format_de(path) if path.is_file() else None
    if ancien is not None and ancien > FORMAT:
        tmp.unlink(missing_ok=True)
        raise FichierInvalide(f"{path.name} : fichier d'un format plus récent (format {ancien}) : il n'est pas écrasé")
    if ancien is not None and ancien < FORMAT:             # on ne perd jamais un fichier d'un format plus ancien : copie « nom.v4.bak »
        migrations.copie_avant_migration(path, ancien)
    tmp.replace(path)


def write_card(path, card: dict, pack, embarque: str = "aucun") -> None:
    _write(path, {"genre": "carte", "carte": card}, pack, embarque, [card])


def write_deck(path, deck: dict, cards: dict[str, dict], pack, embarque: str = "aucun") -> None:
    _write(path, {"genre": "deck", "deck": deck, "cartes": cards}, pack, embarque, list(cards.values()))


# --------------------------------------------------------------------------- lecture
def _migrer(data: dict, nom: str) -> dict:
    """Contenu d'un fichier amené au format courant (étapes de `ETAPES`) ; fichier plus récent ou format abandonné : FichierInvalide."""
    if not isinstance(data.get("format"), int):
        raise FichierInvalide(f"{nom} : format de fichier non reconnu")
    try:
        data, _ = migrations.monter(data, "format", FORMAT, ETAPES, FORMAT, FORMAT_MINIMAL)
    except migrations.TropRecent as exc:
        raise FichierInvalide(f"{nom} : {exc}") from exc
    except migrations.Abandonnee as exc:
        raise FichierInvalide(f"{nom} : {exc}") from exc
    return data


def format_de(path) -> int | None:
    """Format déclaré par un fichier .yacmcard / .yacmdeck (lecture de `contenu.json` seul) ; None s'il est illisible."""
    try:
        with zipfile.ZipFile(path) as zf:
            if zf.getinfo(CONTENU).file_size > MAX_JSON:
                return None
            v = json_sur.loads(zf.read(CONTENU).decode("utf-8")).get("format")
        return v if isinstance(v, int) else None
    except Exception:
        return None


def read(path, pack=None) -> dict:
    """Contenu d'un fichier .yacmcard / .yacmdeck. Avec `pack` (le pack actif), les cartes faites pour un ancien format de ce pack sont étirées au format actuel (voir changement_format). Un JSON brut qui n'est pas de format 4 (dont les cartes V3, abandonnées) est refusé avec un message clair."""
    path = Path(path)
    if est_conteneur(path):
        with zipfile.ZipFile(path) as zf:
            try:
                if zf.getinfo(CONTENU).file_size > MAX_JSON:
                    raise FichierInvalide(f"{path.name} : « {CONTENU} » démesuré")
                data = json_sur.loads(zf.read(CONTENU).decode("utf-8"))
            except KeyError as exc:
                raise FichierInvalide(f"{path.name} : « {CONTENU} » manquant") from exc
            except ValueError as exc:                          # JSON ou UTF-8 invalide
                raise FichierInvalide(f"{path.name} : « {CONTENU} » illisible ({exc})") from exc
        if not isinstance(data, dict):
            raise FichierInvalide(f"{path.name} : contenu inattendu")
        return changement_format.adapter(_migrer(data, path.name), pack)
    try:
        raw = json_sur.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise FichierInvalide(f"{path.name} : fichier illisible ({exc})") from exc
    if isinstance(raw, dict) and isinstance(raw.get("format"), int):      # JSON brut d'une carte (ex. fichier édité à la main)
        return changement_format.adapter(_migrer({"format": raw["format"], "genre": "carte", "carte": raw, "pack": {"id": raw.get("pack", "")}, "embarque": "aucun"}, path.name), pack)
    raise FichierInvalide(f"{path.name} : format de fichier non reconnu")


def has_embedded_pack(path) -> bool:
    if not est_conteneur(path):
        return False
    with zipfile.ZipFile(path) as zf:
        return any(n.startswith("pack/") and n != "pack/" for n in zf.namelist())


def extract_pack(path, dest) -> Path:
    """Extrait le pack embarqué dans `dest` (dossier vidé au préalable) et le renvoie ; refuse les chemins hors du dossier."""
    dest = Path(dest)
    with zipfile.ZipFile(path) as zf:
        check_zip_limits(zf)
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        root = dest.resolve()
        for info in zf.infolist():
            if not info.filename.startswith("pack/") or info.is_dir():
                continue
            target = (dest / info.filename[len("pack/"):]).resolve()
            if root not in target.parents:
                raise FichierInvalide(f"chemin suspect dans le fichier : {info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(info))
    if not (dest / "pack.json").exists():
        raise FichierInvalide("le pack embarqué n'a pas de pack.json")
    return dest


def extract_assets(path, dest, pack) -> list[str]:
    """Ressources du pack embarqué que le pack actif n'a pas (images, polices, dégradés, instantanés de collections), ou qu'il a avec un autre contenu (polices, dégradés seulement) :
    copiées dans `dest` (couche du fichier, prioritaire). Une image que le pack actif possède déjà n'est jamais copiée, même si son contenu diffère :
    « utiliser la version installée » montre les images installées, « utiliser le pack du fichier » (pack actif = pack embarqué) les images du fichier.
    Renvoie les chemins relatifs copiés."""
    dest = Path(dest)
    added: list[str] = []
    if not est_conteneur(path):
        return added
    bases = [b for b in (pack.dir, pack.user) if b is not None]
    with zipfile.ZipFile(path) as zf:
        check_zip_limits(zf)                                   # archive démesurée refusée avant de rien décompresser
        for info in zf.infolist():
            if info.is_dir() or not info.filename.startswith("pack/"):
                continue
            rel = info.filename[len("pack/"):]
            parts = rel.split("/")
            if not chemin_admis(parts, ("images", "polices", "degrades", collections_fichiers.DOSSIER_FICHIER)):
                continue
            data = zf.read(info)
            if any((b / rel).is_file() and (parts[0] == "images" or (b / rel).read_bytes() == data) for b in bases):
                continue                                   # déjà là (images : quel que soit le contenu ; le reste : s'il est identique)
            target = (dest / rel).resolve()
            if dest.resolve() not in target.parents:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            added.append(rel)
    return added


def embedded_has_code(path) -> bool:
    """Le pack embarqué contient-il du Python (nœuds propres) ? Sert à avertir l'utilisateur avant de l'utiliser."""
    if not est_conteneur(path):
        return False
    with zipfile.ZipFile(path) as zf:
        return any(n.startswith("pack/") and n.endswith(".py") for n in zf.namelist())


def cartes_dans(dossier) -> list[Path]:
    """Fichiers de cartes d'un dossier (nouvelle ou ancienne extension), triés par nom."""
    d = Path(dossier)
    return sorted((p for p in d.iterdir() if p.is_file() and p.suffix.lower() in EXTS_CARTE), key=lambda p: p.name) if d.is_dir() else []


LONGUEUR_NOM = 60


def nom_sur(texte: str, repli: str = "carte", longueur: int = LONGUEUR_NOM) -> str:
    """Texte -> nom de fichier sûr (minuscules, a-z 0-9 et « _ », au plus `longueur` caractères, jamais un nom réservé de Windows).
    Un seul algorithme pour les decks, les cartes et les images (l'application et l'importeur l'utilisent tous deux)."""
    import unicodedata
    t = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode()
    t = re.sub(r"[^A-Za-z0-9]+", "_", t).strip("_").lower()[:longueur].strip("_") or repli
    return t + "_" if t in NOMS_RESERVES else t


def nom_libre(dossier, slug: str, pris=None) -> Path:
    """Premier chemin libre « slug.yacmcard », « slug_2.yacmcard »… : une carte de même nom en ancienne extension compte aussi comme prise."""
    d = Path(dossier)
    n, stem = 1, slug
    while any((d / f"{stem}{e}").exists() for e in EXTS_CARTE) or (pris and any(f"{stem}{e}" in pris for e in EXTS_CARTE)):
        n += 1
        stem = f"{slug}_{n}"
    return d / f"{stem}{EXT_CARTE}"
