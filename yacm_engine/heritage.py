"""Héritage dans les fichiers de données d'un pack (aucune notion de jeu) : types (`herite`) et styles (`etend`)."""
from __future__ import annotations

import copy

from .i18n import tr

# Ce qu'un style qui en étend un autre reprend, s'il ne le dit pas lui-même (le nom, l'ordre, la description et `variante` restent propres à chaque style)
STYLE_HERITE = ("type", "types", "groupe", "variante_de", "portee")


def deep_merge(a: dict, b: dict) -> dict:
    """`b` complète ou remplace `a` clé par clé (récursif pour les dictionnaires). Une clé à `null` dans `b` RETIRE la clé héritée de `a`."""
    out = copy.deepcopy(a)
    for k, v in b.items():
        if v is None:
            out.pop(k, None)
        else:
            out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


def resoudre_styles(styles: dict[str, dict], erreurs: list[str]) -> dict[str, dict]:
    """Applique `etend` : un style reprend les `valeurs` et les `etats` d'un autre (qu'il complète ou remplace, `null` compris : ici `null` est une
    valeur, il ne retire rien) et celles de ses propres parents. Un style `abstrait` ne sert que de parent : il n'est pas proposé.
    Chaque style résolu porte `_ancetres` (ses parents, du plus proche au plus lointain) et n'a plus de clé `etend`."""
    faits: dict[str, dict] = {}

    def batir(sid: str, chaine: tuple) -> dict | None:
        if sid in faits:
            return faits[sid]
        st = styles.get(sid)
        if st is None:
            return None
        out = copy.deepcopy(st)
        out["_ancetres"] = []
        pid = st.get("etend")
        if pid:
            par = None if sid in chaine else batir(pid, chaine + (sid,))
            if par is None:
                erreurs.append(tr("Style {sid} : parent « {pid} » introuvable ou héritage circulaire ({chaine})", sid=sid, pid=pid, chaine=" > ".join(chaine + (sid, pid))))
            else:
                for k in STYLE_HERITE:
                    if k not in out and k in par:
                        out[k] = copy.deepcopy(par[k])
                out["valeurs"] = {**copy.deepcopy(par.get("valeurs") or {}), **(st.get("valeurs") or {})}
                out["etats"] = {**copy.deepcopy(par.get("etats") or {}), **(st.get("etats") or {})}
                out["_ancetres"] = [pid] + par["_ancetres"]
        out.pop("etend", None)
        faits[sid] = out
        return out

    for sid in styles:
        batir(sid, ())
    return {k: v for k, v in faits.items() if not styles[k].get("abstrait")}
