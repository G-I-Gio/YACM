"""Champs affichés seulement selon la valeur d'un autre champ de la carte.

Une instance du type déclare, pour un de ses champs, `"ui": {"champs": {"<entrée>": {"visible_si": {"<instance>.<entrée>": ["valeur", …], …}}}}` :
le champ n'est affiché que si TOUTES les conditions sont vraies (la valeur courante de la carte est dans la liste ; la valeur par défaut du type sinon).
S'ajoute à l'état de l'élément (un élément désactivé reste masqué) et à `visible_si_libre` des champs de texte."""
from __future__ import annotations


def conditions(fw) -> dict:
    ctx = getattr(fw, "ctx", None)
    cond = (ctx.spec.get("visible_si") if ctx is not None else None) or {}
    return cond if isinstance(cond, dict) else {}


def remplies(fw, card: dict) -> bool:
    return all(str(fw.ctx.data.val(card, adresse, None)) in {str(v) for v in valeurs} for adresse, valeurs in conditions(fw).items())


def _appliquer(fw, card: dict) -> None:
    """Affiche ou masque selon l'état de l'élément ET les conditions (le champ se ré-affiche quand elles redeviennent vraies)."""
    fw.visible = getattr(fw, "_etat_visible", True) and remplies(fw, card)
    for w in (fw.widget, fw.own_label):
        if w is not None:
            w.setVisible(fw.visible)


def installer(fw, card: dict) -> None:
    """Fait suivre au champ ses conditions : après chaque mise à jour des dépendances ou des états, il se masque si elles ne sont plus remplies (installé une seule fois ; la carte courante est mise à jour à chaque chargement)."""
    if not conditions(fw):
        return
    fw._carte_courante = card
    if getattr(fw, "_visible_si", False):
        return
    fw._visible_si = True
    dependances, etats = fw.maj_dependances, fw.set_states

    def maj(card):
        fw._carte_courante = card
        dependances(card)
        _appliquer(fw, card)

    def etats_(el):
        etats(el)
        fw._etat_visible = fw.visible
        _appliquer(fw, fw._carte_courante)
    fw.maj_dependances, fw.set_states = maj, etats_
