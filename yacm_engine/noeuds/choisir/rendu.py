"""Valeur de `cas` associée à la clé (comparée comme texte) ; `autre` si la clé n'y figure pas. Sortie `valeur`.
Une valeur de `cas` peut être un lien vers un autre élément (`{"lien": [instance, sortie]}`) : c'est alors la valeur de cet élément."""


def rendu(c):
    cas = c.v("cas") or {}
    k = c.v("cle")
    for cand in (k, str(k)):
        if cand in cas:
            return {"valeur": c.resoudre(cas[cand])}
    return {"valeur": c.v("autre")}
