"""Une couleur (ou un dégradé) réglable dans l'onglet Style, à relier aux éléments qui s'y réfèrent. Ne dessine rien. Sortie `couleur`."""


def rendu(c):
    return {"couleur": c.v("peinture")}
