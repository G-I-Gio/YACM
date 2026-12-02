"""Parents d'un type ou d'un style : ce qu'un fichier exporté doit embarquer en plus de ce que les cartes citent."""


def avec_parents_de_style(pack, ids: set) -> set:
    """Un style de variante a besoin de sa variante, un style qui en étend un autre de ses parents (même abstraits)."""
    sts = [pack.styles.get(s) or {} for s in ids]; return set(ids) | {st.get("variante_de") for st in sts} | {a for st in sts for a in st.get("_ancetres", [])}


def avec_parents_de_type(pack, ids: set) -> set:
    """Un type hérité a besoin de ses parents (même abstraits) ; s'arrête sur un cycle d'héritage (refusé au chargement, garde de ceinture)."""
    out = set(ids)
    for t in ids:
        vus = set()
        while t and t not in vus:
            vus.add(t)
            t = (pack.types.get(t) or {}).get("_parent")
            out.add(t)
    return out
