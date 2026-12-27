"""Les monstres de la fiche (1 ou 2). Ne dessine rien : fournit la liste aux autres nœuds (sorties `liste`, `n`, `stats`)."""


def nouveau_monstre(stats) -> dict:
    return {"nom": "", "stats": {k: "" for k, _ in stats}, "or": "", "toucher_auto": True, "toucher": [""] * 10}


def rendu(c):
    stats = c.v("stats")
    liste = [m for m in list(c.v("monstres") or []) if isinstance(m, dict)][:int(c.v("max"))] or [nouveau_monstre(stats)]       # une entrée qui n'est pas un monstre est ignorée
    return {"liste": liste, "n": len(liste), "stats": stats}
