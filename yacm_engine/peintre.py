"""Peintre Qt toujours terminé : une exception pendant le dessin (carte illisible, export annulé) ne doit pas laisser l'image ou le PDF « en cours de peinture » : Qt plante alors à la destruction du support.
Usage : `p = QPainter(support)` puis `proteger(p, dessiner, p, …)`, ou `try: … finally: fermer(p)`."""


def fermer(p) -> None:
    if p.isActive():
        p.end()


def proteger(p, fonction, *args):
    """Appelle `fonction(*args)` (qui dessine avec `p`) et termine toujours le peintre, même en cas d'exception."""
    try:
        return fonction(*args)
    finally:
        fermer(p)
