"""Ressources d'un fichier .yacmcard / .yacmdeck (images, polices, dégradés, instantanés de collections) copiées dans un dossier : jamais d'écrasement silencieux.

Un fichier déjà présent à destination et identique est réutilisé. Un fichier présent mais différent n'est JAMAIS remplacé : une image importée est écrite sous un autre nom
(`nom_importe_<empreinte>.ext`, et la table des renommages permet de corriger les références des cartes importées) ; les autres ressources (polices, dégradés, collections),
qui se retrouvent par leur nom ou leur identifiant, laissent la version locale en place et sont signalées."""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

from .noms_portables import chemin_admis


def _nom_importe(rel: str, data: bytes) -> str:
    """`images/sous/nom.png` → `images/sous/nom_importe_1a2b3c4d.png` (l'empreinte rend le renommage stable : réimporter le même fichier réutilise la même copie)."""
    p = Path(rel)
    return p.with_name(f"{p.stem}_importe_{hashlib.sha1(data).hexdigest()[:8]}{p.suffix}").as_posix()


def _a_copier(path, pack):
    """(chemin relatif, octets) des ressources du pack embarqué que le pack actif n'a pas (images : jamais si le pack actif la possède, quel que soit son contenu ; le reste : s'il est
    absent ou différent)."""
    from . import collections_fichiers, fichiers as F
    bases = [b for b in (pack.dir, pack.user) if b is not None]
    with zipfile.ZipFile(path) as zf:
        F.check_zip_limits(zf)                                  # archive démesurée refusée avant de rien décompresser
        for info in zf.infolist():
            if info.is_dir() or not info.filename.startswith("pack/"):
                continue
            rel = info.filename[len("pack/"):]
            parts = rel.split("/")
            if not chemin_admis(parts, ("images", "polices", "degrades", collections_fichiers.DOSSIER_FICHIER)):
                continue
            data = zf.read(info)
            if not any((b / rel).is_file() and (parts[0] == "images" or (b / rel).read_bytes() == data) for b in bases):
                yield rel, data


def extraire(path, dest, pack) -> dict:
    """Copie dans `dest` les ressources du fichier que le pack actif n'a pas. Renvoie {"ajoutes": [chemins écrits], "renommes": {image d'origine: image écrite} (chemins relatifs à
    `images/`), "conserves": [ressources locales différentes, laissées telles quelles]}. Si l'écriture échoue en route, ce qui vient d'être écrit est retiré."""
    from . import fichiers as F
    dest = Path(dest)
    bilan: dict = {"ajoutes": [], "renommes": {}, "conserves": []}
    if not F.est_conteneur(path):
        return bilan
    racine, ecrits = dest.resolve(), []
    try:
        for rel, data in _a_copier(path, pack):
            cible = (dest / rel).resolve()
            if racine not in cible.parents:
                continue
            if cible.is_file() and cible.read_bytes() == data:
                continue                                            # déjà là, identique
            if cible.exists():                                      # même nom, autre contenu
                if not rel.startswith("images/"):
                    bilan["conserves"].append(rel)
                    continue
                rel_neuf = _nom_importe(rel, data)
                cible = (dest / rel_neuf).resolve()
                bilan["renommes"][rel[len("images/"):]] = rel_neuf[len("images/"):]
                if cible.is_file():
                    continue
                rel = rel_neuf
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(data)
            ecrits.append(cible)
            bilan["ajoutes"].append(rel)
    except OSError:
        for f in ecrits:
            f.unlink(missing_ok=True)
        raise
    return bilan


def remplacer_chaines(obj, table: dict):
    """Copie de `obj` (cartes, valeurs…) où chaque texte égal à une clé de `table` est remplacé par sa valeur ; `obj` n'est pas modifié."""
    if isinstance(obj, str):
        return table.get(obj, obj)
    if isinstance(obj, dict):
        return {k: remplacer_chaines(v, table) for k, v in obj.items()}
    if isinstance(obj, list):
        return [remplacer_chaines(v, table) for v in obj]
    return obj
