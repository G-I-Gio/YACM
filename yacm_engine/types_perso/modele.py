"""Carte-modèle du mode éditeur de type : ouverture, enregistrement dans le type."""
from __future__ import annotations

import copy
from pathlib import Path

from .elements import reparer_blocs
from .fichiers import _ecrire, _lire, dossier_de, nettoyer, rapatrier_images
from .versions import sauvegarder


def carte_modele(pack, variante: str) -> dict:
    """Carte-modèle d'une variante pour le mode éditeur : une carte neuve de cette variante, tous les calques déverrouillés."""
    from .. import styles as sty
    tid = (pack.styles.get(variante) or {}).get("type")
    if tid in pack.types_perso:
        reparer_blocs(pack, tid)
        pack.edition.add(tid)                                   # le modèle s'ouvre avec tout modifiable ; `fin_edition` le referme
    carte = sty.new_card(pack, variante)
    carte["verrous"] = {k: False for k in carte.get("verrous", {})}
    return carte


def fin_edition(pack) -> None:
    """Sortie de l'éditeur de type : ce que les types déclarent définitif redevient non modifiable sur les cartes."""
    pack.edition.clear()


def enregistrer_modele(pack, card: dict) -> None:
    """Écrit la carte-modèle dans le type personnel : les réglages gérés par le style, les états, l'ordre, la marge et les objets vont dans la VARIANTE ;
    les contenus par défaut (textes…) vont dans le TYPE. Les verrous du style ne sont pas touchés. Le pack est rechargé."""
    from .. import styles as sty
    tid, var = card.get("type"), card.get("variante")
    if tid not in pack.types_perso or pack.types_perso[tid]["etat"] != "ok":
        raise ValueError("cette carte n'est pas d'un de vos types")
    st = pack.styles.get(var)
    if st is None or st.get("type") != tid:
        raise ValueError("variante introuvable")
    dossier = dossier_de(pack, tid)
    sauvegarder(pack, tid, "avant enregistrement du modèle")
    mm = sty.managed_map(pack, tid)
    # --- variante
    neuf = sty.save_style(pack, card, st.get("nom", var), var, st.get("groupe", "Mes styles"), "type")
    out = nettoyer(st)
    out["valeurs"] = {**{a: v for a, v in (out.get("valeurs") or {}).items() if a not in mm}, **neuf["valeurs"]}
    out["etats"] = neuf.get("etats", {})
    for cle in ("ordre_calques", "marge"):
        if cle in neuf:
            out[cle] = neuf[cle]
        else:
            out.pop(cle, None)
    objets = [nettoyer(o) for o in (card.get("objets") or [])]
    if objets:
        out["objets"] = objets
        rapatrier_images(pack, objets, dossier)
    else:
        out.pop("objets", None)
    # --- contenus par défaut (non gérés par le style) : dans le type
    typ = _lire(dossier / "type.json")
    defauts = sty.content_defaults(pack, tid)
    for adr, val in (card.get("valeurs") or {}).items():
        if adr in mm or adr not in defauts or val == defauts[adr]:
            continue
        iid, _, nom = adr.partition(".")
        if iid in typ["graphe"]:
            typ["graphe"][iid].setdefault("entrees", {})[nom] = copy.deepcopy(val)
    chemin_style = Path(st["_chemin"])
    _ecrire(chemin_style, out)
    _ecrire(dossier / "type.json", typ)
    pack.reload()
