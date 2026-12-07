"""Impression, lot 2 : d'où viennent les dos, comment on les apparie aux cartes, et dans quel ordre on imprime (sans interface).

Une *source de dos* est soit un autre projet (ses cartes, dans l'ordre du deck), soit un dossier de PNG (ordre alphabétique « naturel »),
soit rien (« Sans dos »). Un *dos* est une entrée {"nom", "genre": "carte"|"png", "ref": chemin}. L'appariement dit, pour chaque carte, quel
dos (indice dans la liste, ou None = sans dos) ; `sequence` en tire la liste de tirage, quantités comprises.
"""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtGui import QImage

from yacm_engine import fichiers, impression as imp
from yacm_engine.pack import read_json

SANS_DOS = None
RECTO = "recto"        # « Identique au recto » : le verso est le recto lui-même (cartes sans dos propre)
EXTS_IMAGE = (".png",)


def cle_naturelle(nom: str):
    """Tri « humain » : carte2 avant carte10."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", nom)]


# ------------------------------------------------------------------ sources
def dossier_projet(ws, ref=None) -> Path | None:
    """Dossier d'un projet : `ref` = None (projet ouvert), un slug de PROJETS, ou directement un dossier (deck lu depuis un fichier)."""
    if ref is None:
        return ws.project
    return Path(ref) if isinstance(ref, Path) else ws.user / "PROJETS" / ref


def cartes_du_projet(ws, ref=None) -> list[Path]:
    """Fichiers de cartes d'un projet, dans l'ordre de son deck."""
    dossier = dossier_projet(ws, ref)
    if dossier is None:
        return []
    if ws.project is not None and dossier.resolve() == ws.project.resolve():
        return ws.card_files()
    try:
        ordre = read_json(dossier / "deck.json").get("ordre", []) if (dossier / "deck.json").exists() else []
    except Exception:
        ordre = []
    fich = {p.name: p for p in fichiers.cartes_dans(dossier)}
    reste = sorted((n for n in fich if n not in ordre), key=lambda n: fich[n].stat().st_mtime)
    return [fich[n] for n in [n for n in ordre if n in fich] + reste]


def couches_ressources(ws, *refs) -> list[Path]:
    """Dossiers d'images propres aux projets utilisés (rectos, dos), puis ceux du projet ouvert : sans eux, les images embarquées
    dans un autre projet ou un fichier ne s'afficheraient pas."""
    out = []
    for r in refs:
        d = dossier_projet(ws, r)
        if d is not None and (d / "ressources").is_dir() and d / "ressources" not in out:
            out.append(d / "ressources")
    return out + [c for c in ws.layer_dirs() if c not in out]


def png_du_dossier(dossier) -> list[Path]:
    d = Path(dossier)
    if not d.is_dir():
        return []
    return sorted((p for p in d.iterdir() if p.is_file() and p.suffix.lower() in EXTS_IMAGE), key=lambda p: cle_naturelle(p.name))


def dos_depuis_projet(ws, ref=None) -> list[dict]:
    return [{"nom": p.stem, "genre": "carte", "ref": p} for p in cartes_du_projet(ws, ref)]


def dos_depuis_dossier(dossier) -> list[dict]:
    return [{"nom": p.stem, "genre": "png", "ref": p} for p in png_du_dossier(dossier)]


# ------------------------------------------------------------------ appariement
def apparier(n_cartes: int, n_dos: int, recto: bool = False) -> dict:
    """Appariement proposé. Renvoie {"dos": [indice, None ou RECTO par carte], "auto": bool}.
    `recto` (source « Le recto (identique) ») : chaque carte sert de dos à elle-même.
    Aucun dos : tout « sans dos ». Un seul dos : il sert à toutes les cartes. Autant de dos que de cartes : par ordre.
    Sinon (`auto` faux) : premier dos partout, à corriger dans le tableau."""
    if recto:
        return {"dos": [RECTO] * n_cartes, "auto": True}
    if n_dos <= 0:
        return {"dos": [SANS_DOS] * n_cartes, "auto": True}
    if n_dos == 1:
        return {"dos": [0] * n_cartes, "auto": True}
    if n_dos == n_cartes:
        return {"dos": list(range(n_cartes)), "auto": True}
    return {"dos": [0] * n_cartes, "auto": False}


# ------------------------------------------------------------------ quantités (enregistrées dans le deck)
QUANTITE_MAX = 999                                     # bornes du champ de la fenêtre : une valeur plus grande, venue d'un deck modifié à la main, est ignorée
def quantites(deck: dict) -> dict:
    q = (deck.get("impression") or {}).get("quantites")
    return {k: v for k, v in q.items() if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= QUANTITE_MAX} if isinstance(q, dict) else {}


def quantite(deck: dict, nom: str) -> int:
    return quantites(deck).get(nom, 1)


def fixer_quantite(deck: dict, nom: str, n: int) -> None:
    """Quantité d'une carte (1 = valeur par défaut, donc non écrite). Écrit dans `deck`, à enregistrer ensuite."""
    imp_ = deck.setdefault("impression", {})
    q = imp_.setdefault("quantites", {})
    n = max(0, int(n))
    if n == 1:
        q.pop(nom, None)
    else:
        q[nom] = n
    if not q:
        imp_.pop("quantites", None)
    if not imp_:
        deck.pop("impression", None)


def cle_verso(i_carte: int, dos, avec_dos: bool) -> str | None:
    """Clé d'image du verso d'une carte : celle de son recto (`r<i>`, donc rendue une seule fois) pour RECTO, `d<j>` pour le dos n° j, None sans dos."""
    if dos == RECTO:
        return f"r{i_carte}"
    return None if (dos is None or not avec_dos) else f"d{dos}"


def sequence(cartes: list, dos_par_carte: list, quantites_: list[int] | None = None, incluses: list[bool] | None = None) -> list[tuple]:
    """Liste de tirage : [(carte, indice_dos ou None)], chaque carte répétée selon sa quantité, les cartes décochées omises."""
    out = []
    for i, c in enumerate(cartes):
        if incluses is not None and not incluses[i]:
            continue
        n = 1 if quantites_ is None else quantites_[i]
        out += [(c, dos_par_carte[i])] * max(0, n)
    return out


# ------------------------------------------------------------------ images
def image_dos(dos: dict, ws, pack, taille_mm=None, fond_perdu_mm=None, dpi=None, mode: str = "uni", couleur: str | None = None, bord: dict | None = None):
    """Dos prêt à imprimer (même taille que le recto, fond perdu compris). Renvoie (image, plan).
    Une carte est rendue comme un recto ; un PNG est amené à la taille de la carte sans déformation, puis entouré de son fond perdu."""
    if dos["genre"] == "carte":
        return imp.rendre_pour_impression(ws.load_card(dos["ref"]), pack, taille_mm, fond_perdu_mm, dpi, mode, couleur, bord)
    base = imp.parametres(pack)
    taille_mm = taille_mm or base["taille_mm"]
    fp = base["fond_perdu_mm"] if fond_perdu_mm is None else fond_perdu_mm
    dpi = dpi or base["dpi"]
    b = imp.bord_effectif(base, bord)
    pl = imp.plan(pack.format, taille_mm, fp, dpi, b["mm"])
    img = QImage(str(dos["ref"]))
    if img.isNull():
        raise ValueError(f"Image de dos illisible : {Path(dos['ref']).name}")
    carte = imp.habiller(imp.adapter_a_la_carte(img, pl["visuel"][2:]), pl, b["coins"], b["rayon_mm"], b["visuel_rayon_mm"])
    return imp.fond_perdu(carte, *pl["fond"], mode=mode, couleur=couleur), pl


# ------------------------------------------------------------------ quantités d'un projet quelconque (actif ou non)
def charger_quantites(ws, ref=None) -> dict:
    d = dossier_projet(ws, ref)
    if d is None:
        return {}
    if ws.project is not None and d.resolve() == ws.project.resolve():
        return quantites(ws.deck())
    try:
        return quantites(read_json(d / "deck.json")) if (d / "deck.json").exists() else {}
    except Exception:
        return {}


def enregistrer_quantites(ws, ref, valeurs: dict) -> None:
    """Écrit les quantités (nom de fichier → n) dans le deck du projet ; 1 = valeur par défaut, non écrite. Un deck lu depuis un fichier
    (dossier temporaire) n'est pas modifié."""
    d = dossier_projet(ws, ref)
    if d is None or isinstance(ref, Path):
        return
    actif = ws.project is not None and d.resolve() == ws.project.resolve()
    if actif:
        deck = ws.deck()
    else:
        try:
            deck = read_json(d / "deck.json") if (d / "deck.json").exists() else {}
        except Exception:
            return                                              # deck illisible : on n'y touche pas
    avant = quantites(deck)
    for nom in set(avant) | set(valeurs):
        fixer_quantite(deck, nom, valeurs.get(nom, 1))
    if quantites(deck) == avant:
        return
    if actif:
        ws.save_deck(deck)
    else:
        from .workspace import write_json
        write_json(d / "deck.json", deck)
