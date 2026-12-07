"""Profils d'export PDF : un jeu de réglages d'impression nommé, rangé en sections facultatives (carte, papier, repères, calage).

Un profil ne remplace que les sections qu'il contient : on peut avoir un profil « cartes » (section carte seule) et un profil « papier » (papier et
repères) et les appliquer l'un après l'autre. Le deck garde une *copie* des réglages (à plat, mêmes clés que `reglages_impression`) et, pour chaque
section, l'identifiant du profil d'origine : le profil n'est jamais relu en silence, la mise à jour est une action volontaire.

Format d'un profil (JSON) :
    {"id": "...", "nom": "...", "genre": "pdf", "ordre": 10, "modifiable": false, "sections": {"carte": {...}, "papier": {...}, ...}}
Tout est lu avec tolérance (`profil` renvoie None si rien d'utilisable) : une valeur de mauvais type est ignorée, jamais une exception.
Ce module ne connaît ni interface ni jeu."""
from __future__ import annotations

import math

from . import entrees_palette, reglages_impression as R, section_export
from .i18n import N_
from .nombres import fini

GENRE = "pdf"
SECTIONS = tuple(R.SECTIONS)                       # carte, papier, repères, calage
PERSONNELLES = ("calage",)                         # sections qui dépendent de la machine de l'utilisateur : jamais embarquées dans un deck partagé
ID_DEFAUT_PACK = "defaut_pack"
NOM_DEFAUT_PACK = N_("Défaut du pack")
A_JOUR, MODIFIE, INTROUVABLE, AUCUN = "a_jour", "modifie", "introuvable", "aucun"


def _section(brut) -> dict:
    """Réglages valides d'une section (on ne garde que les clés connues de cette section ; les autres, ainsi que les valeurs invalides, sont ignorées)."""
    return {k: v for k, v in brut.items() if isinstance(k, str) and R.valide(k, v)} if isinstance(brut, dict) else {}


def profil(brut, repli: str = "") -> dict | None:
    """Profil remis en forme depuis un contenu de fichier, ou None s'il n'a aucune section utilisable. `repli` : identifiant de secours (nom du fichier)."""
    if not isinstance(brut, dict) or brut.get("genre", GENRE) != GENRE or not isinstance(brut.get("sections"), dict):
        return None
    sections = {}
    for nom, cles in R.SECTIONS.items():
        valeurs = {k: v for k, v in _section(brut["sections"].get(nom)).items() if k in cles}
        if valeurs:
            sections[nom] = valeurs
    if not sections:
        return None
    ident = entrees_palette.id_sur(brut.get("id"), repli or "profil")
    ordre = brut.get("ordre")
    return {"id": ident, "nom": brut["nom"] if isinstance(brut.get("nom"), str) and brut["nom"].strip() else ident, "genre": GENRE,
            "ordre": ordre if fini(ordre) else 1000,
            "modifiable": brut.get("modifiable") is not False, "sections": sections}


def sections_du_profil(p: dict) -> list[str]:
    """Sections que contient le profil, dans l'ordre habituel."""
    return [s for s in SECTIONS if s in (p.get("sections") or {})]


def appliquer(reglages: dict, origines: dict, p: dict, sections=None) -> tuple[dict, dict]:
    """Réglages et origines après application de `p` (seulement les sections demandées parmi celles qu'il contient). Les entrées ne sont pas modifiées."""
    voulues = [s for s in sections_du_profil(p) if sections is None or s in sections]
    r, o = dict(reglages), dict(origines)
    for s in voulues:
        r.update(p["sections"][s])
        o[s] = p["id"]
    return r, o


def extraire(reglages: dict, sections, ident: str, nom: str, ordre: int = 1000) -> dict | None:
    """Profil fait des sections choisies d'après les réglages courants (seules les clés présentes et valides sont reprises) ; None si rien à enregistrer."""
    brut = {"id": ident, "nom": nom, "ordre": ordre, "genre": GENRE,
            "sections": {s: {k: reglages[k] for k in R.SECTIONS[s] if k in reglages} for s in sections if s in R.SECTIONS}}
    return profil(brut, ident)


def _egal(a, b) -> bool:
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_egal(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    return a == b


def ecarts(reglages: dict, p: dict) -> dict[str, bool]:
    """Pour chaque section du profil : les réglages courants s'en écartent-ils ? (une clé absente des réglages compte comme un écart)"""
    return {s: any(k not in reglages or not _egal(reglages[k], v) for k, v in p["sections"][s].items()) for s in sections_du_profil(p)}


def etat(reglages: dict, origines: dict, bibliotheque: dict) -> dict[str, str]:
    """État de chaque section : `a_jour`, `modifie`, `introuvable` (le profil d'origine n'existe plus) ou `aucun` (aucune origine : réglages à la main).
    `bibliotheque` : {identifiant: profil}."""
    out = {}
    for s in SECTIONS:
        ident = (origines or {}).get(s)
        p = bibliotheque.get(ident) if isinstance(ident, str) else None
        if not isinstance(ident, str) or not ident:
            out[s] = AUCUN
        elif p is None or s not in (p.get("sections") or {}):
            out[s] = INTROUVABLE
        else:
            out[s] = MODIFIE if ecarts(reglages, {"sections": {s: p["sections"][s]}})[s] else A_JOUR
    return out


def sans_personnel(p: dict) -> dict:
    """Copie du profil sans les sections personnelles (calage) : ce qui peut voyager dans un deck partagé."""
    return {**p, "sections": {s: v for s, v in p["sections"].items() if s not in PERSONNELLES}}


MAX_EMBARQUES = 50                                 # profils qu'un deck partagé peut porter (au-delà : ignorés)
PARTAGEABLES = ("USERDATA", "FICHIER")             # profils qui voyagent avec un deck ; ceux du pack, le destinataire les a (même pack)


def embarques(brut) -> dict[str, dict]:
    """Profils portés par un deck reçu (`impression.profils` : {identifiant: profil}), lus avec la même tolérance qu'un fichier de profil : le calage est retiré,
    ce qui n'est pas un profil utilisable est ignoré, le nombre est borné."""
    if not isinstance(brut, dict):
        return {}
    out: dict[str, dict] = {}
    for cle, valeur in list(brut.items())[:MAX_EMBARQUES]:
        ident = entrees_palette.id_sur(cle, "")
        p = profil({**valeur, "id": ident}, ident) if ident and isinstance(valeur, dict) else None
        if p is not None:
            p = sans_personnel(p)
            if p["sections"]:
                out[ident] = p
    return out


def pour_partage(reglages: dict, origines: dict, biblio: dict) -> tuple[dict, dict, dict]:
    """(réglages, origines, profils) d'un deck qui va être partagé : le calage (personnel) est retiré des réglages et des origines, et les profils d'origine
    qui sont à l'utilisateur ou au fichier (pas ceux du pack) sont joints, sans leur calage. Les entrées ne sont pas modifiées."""
    perso = {k for s in PERSONNELLES for k in R.SECTIONS[s]}
    r = {k: v for k, v in reglages.items() if k not in perso}
    o = {s: i for s, i in origines.items() if s not in PERSONNELLES}
    joints = {}
    for ident in dict.fromkeys(o.values()):
        p = biblio.get(ident)
        if p is not None and p.get("_origine") in PARTAGEABLES:
            p = sans_personnel(p)
            if p["sections"]:
                joints[ident] = {k: p[k] for k in ("id", "nom", "ordre", "sections")}
    return r, o, joints


def implicite_du_pack(manifest) -> dict | None:
    """Profil « Défaut du pack » déduit de l'ancienne section `export.impression` de pack.json (carte et repères seulement), ou None s'il n'y en a pas."""
    brut = section_export.section(manifest, "impression")
    if not isinstance(brut, dict):
        return None
    carte = {k: brut[k] for k in ("taille_mm", "fond_perdu_mm", "dpi", "bord_blanc_mm", "coins", "rayon_coin_mm") if k in brut}
    rayon = brut.get("visuel_rayon_mm")
    if isinstance(rayon, (int, float)) and not isinstance(rayon, bool):
        carte["visuel_arrondi"] = rayon > 0
        if rayon > 0:
            carte["visuel_rayon_mm"] = rayon
    reperes = {k: brut[k] for k in ("reperes_mode", "reperes_faces") if k in brut}
    return profil({"id": ID_DEFAUT_PACK, "nom": NOM_DEFAUT_PACK, "ordre": 0, "modifiable": False,
                   "sections": {"carte": carte, "reperes": reperes}}, ID_DEFAUT_PACK)
