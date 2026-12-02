"""Nombre d'éléments d'une liste (au moins `minimum`) : sortie `n`, utilisable pour choisir une mise en page."""


def rendu(c):
    liste = c.v("liste") or []
    return {"n": max(int(c.v("minimum") or 0), len(liste))}
