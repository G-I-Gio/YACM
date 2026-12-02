"""Valeur de `cas` associée à la clé (comparée comme texte) ; `autre` si la clé n'y figure pas. Sortie `valeur`."""


def rendu(c):
    cas = c.v("cas") or {}
    k = c.v("cle")
    for cand in (k, str(k)):
        if cand in cas:
            return {"valeur": cas[cand]}
    return {"valeur": c.v("autre")}
