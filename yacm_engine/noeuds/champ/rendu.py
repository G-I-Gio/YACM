"""Champ sans affichage : une valeur saisie dans l'onglet Contenu, rien n'est dessiné. Sa sortie `texte` peut être liée à d'autres éléments
(par exemple pour piloter une table)."""


def rendu(c):
    v = c.v("valeur")
    return {"texte": "" if v is None else str(v)}
