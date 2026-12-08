"""Bibliothèque de profils d'export PDF, en trois couches (voir `profils_pdf` pour le profil lui-même).

- le **pack** : `profils_pdf/*.json` dans le dossier du pack (origine `DATA`) ;
- l'**utilisateur** : `profils_pdf/*.json` dans son dossier de données (origine `USERDATA`) ;
- le **fichier** ouvert (deck) : `ressources/profils_pdf/*.json` (origine `FICHIER`).
Un profil de l'utilisateur ou d'un fichier ne remplace jamais celui du pack : de même identifiant et de contenu différent, il garde sa place sous l'identifiant
`…~perso` ou `…~fichier`, et son nom est suivi de « (perso) » ou « (fichier) ». Un profil identique à un autre n'apparaît qu'une fois.

Droits du pack (`pack.json`) : `"export": {"pdf": {"profil_defaut": "<id>", "ajouter": false}}` ; `"modifiable": false` dans un profil du pack interdit de
le modifier sur place (on le duplique). Un pack sans profils en fichier garde un profil implicite, « Défaut du pack », déduit de `export.impression`.
Tout est lu avec tolérance : un fichier illisible ou sans section utilisable est signalé dans la liste d'erreurs et ignoré."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from . import json_sur
from . import droits_palettes, fichiers, profils_pdf, section_export
from .i18n import tr

DOSSIER = "profils_pdf"
EXTENSION = ".yacmprofil"                       # fichier d'échange : un profil, en JSON, sans identifiant (il en reçoit un nouveau à l'import)
MAX_OCTETS = 200_000                          # un profil est un petit fichier : au-delà, ce n'est pas un profil
SUFFIXES = {"USERDATA": "perso", "FICHIER": "fichier"}


def _couches(pack) -> list[tuple[Path, str]]:
    bases = [(getattr(pack, "dir", None), "DATA"), (getattr(pack, "user", None), "USERDATA")]
    bases += [(l, "FICHIER") for l in reversed(getattr(pack, "layers", None) or [])]
    return [(Path(b), o) for b, o in bases if b is not None]


def _lire(chemin: Path):
    if chemin.stat().st_size > MAX_OCTETS:
        raise ValueError(tr("fichier trop gros"))
    return json_sur.loads(chemin.read_text(encoding="utf-8"))


def _contenu(p: dict) -> tuple:
    return (p["nom"], json.dumps(p["sections"], sort_keys=True))


def _lister(base: Path, origine: str, erreurs: list[str]) -> list[dict]:
    out = []
    for chemin in sorted((base / DOSSIER).glob("*.json")):
        try:
            p = profils_pdf.profil(_lire(chemin), chemin.stem)
            if p is None:
                raise ValueError(tr("aucune section utilisable"))
            out.append({**p, "_origine": origine, "_chemin": str(chemin), "_id_fichier": p["id"]})
        except (OSError, ValueError) as exc:
            erreurs.append(tr("Profil d'impression invalide {f} : {e}", f=chemin.name, e=exc))
    return out


def _poser(res: dict[str, dict], p: dict, origine: str) -> None:
    """Range `p` dans `res` : de même identifiant et de contenu différent qu'un profil déjà là, il prend un identifiant `…~perso` ou `…~fichier` (numéroté s'il est lui-même
    déjà pris : aucun profil n'en écrase un autre), garde dans `_jumeau_de` l'identifiant d'origine, et un nom différent ; identique, il n'apparaît pas."""
    ancien = res.get(p["id"])
    if ancien is not None:
        if _contenu(ancien) == _contenu(p):
            return                                                    # identique : on garde la première origine
        suffixe = SUFFIXES.get(origine, origine.lower())
        origine_id, n = p["id"], 1
        p["_jumeau_de"] = origine_id
        p["id"] = f"{origine_id}~{suffixe}"
        while p["id"] in res:
            n += 1
            p["id"] = f"{origine_id}~{suffixe}{n}"
        if p["nom"] == ancien["nom"]:
            p["nom"] = f'{p["nom"]} ({suffixe})'
    res[p["id"]] = p


def charger(pack) -> tuple[dict[str, dict], list[str]]:
    """({identifiant: profil}, erreurs) de toutes les couches, triés par `ordre` puis `nom`. Chaque profil porte `_origine` et `_chemin` (vide pour l'implicite) ; celui dont
    l'identifiant a dû changer porte aussi `_jumeau_de` (l'identifiant d'origine), et chacun `_id_fichier` (l'identifiant écrit dans son fichier)."""
    res: dict[str, dict] = {}
    erreurs: list[str] = []
    couches = _couches(pack)
    if not any(o == "DATA" for _, o in couches):
        res.update(_du_pack(pack))                                    # pas de dossier de pack : le profil implicite, s'il y en a un
    for base, origine in couches:
        for p in _lister(base, origine, erreurs):
            _poser(res, p, origine)
        if origine == "DATA" and not any(p["_origine"] == "DATA" for p in res.values()):
            res.update(_du_pack(pack))                                # profil implicite « Défaut du pack » : posé avant les couches suivantes, qu'un profil du
    return dict(sorted(res.items(), key=lambda kv: (kv[1]["ordre"], kv[1]["nom"].lower()))), erreurs      # fichier de même identifiant ne peut donc pas masquer


def conflits(biblio: dict) -> list[dict]:
    """[{"id", "mien", "fichier"}] : les profils (du pack ou de l'utilisateur) dont le fichier ouvert porte une autre version. Rien n'est tranché ici.
    Un profil du fichier est « l'autre version » d'un des miens seulement si `charger` l'a rangé comme son jumeau (`_jumeau_de`) : son identifiant seul n'en décide pas."""
    out = []
    for fichier in biblio.values():
        base = fichier.get("_jumeau_de")
        mien = biblio.get(base) if base else None
        if mien and mien.get("_origine") in ("DATA", "USERDATA") and fichier.get("_origine") == "FICHIER":
            out.append({"id": base, "mien": mien, "fichier": fichier})
    return out


_NOM_SIMPLE = re.compile(r"[A-Za-z0-9_~-]{1,80}")


def nom_de_fichier(ident: str, deja: set[str]) -> str:
    """Nom (sans extension) sous lequel ranger un profil dont on ne maîtrise pas l'identifiant (deck reçu) : l'identifiant lui-même s'il fait un nom de fichier sûr sur tous les
    systèmes, sinon un nom dérivé (lettres et chiffres, plus une empreinte de l'identifiant). Jamais deux noms égaux à la casse près (Windows et macOS ne les distinguent pas) :
    `deja` (noms en minuscules déjà pris, mis à jour ici) le garantit. L'identifiant, lui, reste écrit dans le fichier."""
    simple = _NOM_SIMPLE.fullmatch(ident) and ident.split("~")[0].lower() not in fichiers.NOMS_RESERVES
    nom = ident if simple else f"{fichiers.nom_sur(ident, 'profil', 40)}-{hashlib.sha1(ident.encode('utf-8', 'surrogatepass')).hexdigest()[:8]}"
    base, n = nom, 1
    while nom.lower() in deja:
        n += 1
        nom = f"{base}-{n}"
    deja.add(nom.lower())
    return nom


def vers_fichier(p: dict) -> dict:
    """Contenu d'un fichier d'échange `.yacmprofil` : le nom, l'ordre et les sections du profil, rien d'autre (ni identifiant, ni chemin, ni droits)."""
    return {"format": 1, "genre": profils_pdf.GENRE, "nom": p["nom"], "ordre": p["ordre"], "sections": p["sections"]}


def depuis_fichier(chemin) -> dict:
    """Profil lu dans un fichier `.yacmprofil` (taille bornée, valeurs validées, aucun code). Lève ValueError, avec un texte lisible, si ce n'est pas un profil."""
    chemin = Path(chemin)
    try:
        p = profils_pdf.profil(_lire(chemin), chemin.stem)
    except (OSError, ValueError) as exc:                          # JSON cassé ou trop gros, fichier illisible
        raise ValueError(tr("« {f} » n'est pas un profil lisible : {e}", f=chemin.name, e=exc)) from exc
    if p is None:
        raise ValueError(tr("« {f} » ne contient aucun réglage d'impression utilisable.", f=chemin.name))
    return p


def droit_ajouter(manifest) -> bool:
    """Le pack laisse-t-il l'utilisateur créer ses propres profils ? (vrai par défaut)"""
    pdf = section_export.section(manifest if isinstance(manifest, dict) else {}, "pdf")
    return not (isinstance(pdf, dict) and pdf.get("ajouter", True) is False)


def modifiable(profil: dict | None) -> bool:
    """Un profil du pack se modifie sauf `"modifiable": false` ; ceux de l'utilisateur ou du fichier, toujours."""
    return droits_palettes.est_modifiable(profil)


def _du_pack(pack) -> dict[str, dict]:
    """Profils du pack seulement (fichiers du pack, sinon le profil implicite), triés comme la bibliothèque."""
    brut = [p for p in _lister(Path(pack.dir), "DATA", []) ] if getattr(pack, "dir", None) else []
    if not brut:
        implicite = profils_pdf.implicite_du_pack(getattr(pack, "manifest", None))
        brut = [{**implicite, "_origine": "DATA", "_chemin": ""}] if implicite is not None else []
    return {p["id"]: p for p in sorted(brut, key=lambda q: (q["ordre"], q["nom"].lower()))}


def profil_defaut(pack) -> dict | None:
    """Profil par défaut du pack : celui que désigne `export.pdf.profil_defaut` s'il existe parmi les profils du pack, sinon le premier profil du pack."""
    du_pack = _du_pack(pack)
    voulu = section_export.section(getattr(pack, "manifest", None) or {}, "pdf")
    ident = voulu.get("profil_defaut") if isinstance(voulu, dict) else None
    return du_pack.get(ident) if isinstance(ident, str) and ident in du_pack else next(iter(du_pack.values()), None)


def reglages_du_defaut(pack) -> dict:
    """Réglages d'impression que donne le profil par défaut du pack, dans la forme de `export.impression` (taille, fond perdu, résolution…), ou {}."""
    p = profil_defaut(pack)
    if p is None:
        return {}
    carte, reperes = p["sections"].get("carte", {}), p["sections"].get("reperes", {})
    out = {k: carte[k] for k in ("taille_mm", "fond_perdu_mm", "dpi", "bord_blanc_mm", "coins", "rayon_coin_mm") if k in carte}
    if "visuel_arrondi" in carte or "visuel_rayon_mm" in carte:
        out["visuel_rayon_mm"] = carte.get("visuel_rayon_mm", 0) if carte.get("visuel_arrondi", True) else 0
    out.update({k: reperes[k] for k in ("reperes_mode", "reperes_faces") if k in reperes})
    return out


def erreurs(pack) -> list[str]:
    """Avertissements pour l'auteur du pack : section `export.pdf` mal formée, profils du pack illisibles, `profil_defaut` inconnu."""
    manifeste = getattr(pack, "manifest", None) or {}
    brut = section_export.section(manifeste, "pdf")
    out = []
    if brut is not None and not isinstance(brut, dict):
        out.append(tr("pack.json : « export.pdf » doit être un objet ; il est ignoré."))
    elif isinstance(brut, dict):
        if not isinstance(brut.get("ajouter", True), bool):
            out.append(tr("pack.json : « export.pdf.ajouter » doit être vrai ou faux."))
        if "profil_defaut" in brut and not isinstance(brut["profil_defaut"], str):
            out.append(tr("pack.json : « export.pdf.profil_defaut » doit être un identifiant (texte)."))
    problemes: list[str] = []
    du_pack = {p["id"] for p in _lister(Path(pack.dir), "DATA", problemes)} if getattr(pack, "dir", None) else set()
    out += problemes
    voulu = brut.get("profil_defaut") if isinstance(brut, dict) else None
    if isinstance(voulu, str) and du_pack and voulu not in du_pack:
        out.append(tr("pack.json : « export.pdf.profil_defaut » désigne un profil qui n'existe pas : {i}", i=voulu))
    return out
