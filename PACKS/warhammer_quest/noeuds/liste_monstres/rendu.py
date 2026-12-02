"""Les monstres de la fiche (1 ou 2). Ne dessine rien : fournit la liste aux autres nœuds (sorties `liste`, `n`, `stats`)."""


def nouveau_monstre(stats) -> dict:
    return {"nom": "", "stats": {k: "" for k, _ in stats}, "or": "", "toucher_auto": True, "toucher": [""] * 10}


def rendu(c):
    stats = c.v("stats")
    liste = list(c.v("monstres") or [])[:int(c.v("max"))] or [nouveau_monstre(stats)]
    return {"liste": liste, "n": len(liste), "stats": stats}
