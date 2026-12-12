"""Bouton ↺ des réglages de style : remet le réglage à sa valeur d'origine (celle du style ou du type avec lequel la carte a été ouverte ;
sans valeur propre au style, le réglage est retiré de la carte et retrouve celle du type)."""
from __future__ import annotations

import copy

from PySide6.QtWidgets import QHBoxLayout, QToolButton, QWidget
from yacm_engine.i18n import tr

SANS_BOUTON = ("case_actif", "case_image")                     # réglés par l'état de l'élément, pas par une valeur de style


def valeur_origine(card: dict, adresse: str):
    """(trouvee, valeur) : valeur du style d'origine pour cette adresse."""
    snap = (card.get("style_origine") or {}).get("snapshot") or {}
    return (adresse in snap), copy.deepcopy(snap.get(adresse))


def a_changer(card: dict, adresse: str) -> bool:
    """Vrai si le réglage diffère de sa valeur d'origine (donc si ↺ ferait quelque chose)."""
    valeurs = card.get("valeurs") or {}
    trouvee, valeur = valeur_origine(card, adresse)
    return (valeurs.get(adresse) != valeur) if trouvee else (adresse in valeurs)


def reinitialiser(win, fw) -> bool:
    """Remet `fw` à sa valeur d'origine dans la carte en cours ; renvoie False si rien n'a changé."""
    adresse = fw.ctx.path()
    if not a_changer(win.card, adresse):
        return False
    valeurs = win.card.setdefault("valeurs", {})
    trouvee, valeur = valeur_origine(win.card, adresse)
    if trouvee:
        valeurs[adresse] = valeur
    else:
        del valeurs[adresse]
    win.commit()
    win.sync_ui()
    return True


def _placer(layout, b) -> None:
    """À droite du réglage : au bout de la ligne ; pour un réglage empilé (étiquette puis boutons), sur la ligne de l'étiquette."""
    premier = layout.itemAt(0) if not isinstance(layout, QHBoxLayout) and layout.count() else None
    cible = premier.widget() if premier is not None else None
    if cible is None:
        layout.addWidget(b)
        return
    layout.takeAt(0)
    ligne = QWidget()
    h = QHBoxLayout(ligne)
    h.setContentsMargins(0, 0, 0, 0)
    h.addWidget(cible, 1)
    h.addWidget(b)
    layout.insertWidget(0, ligne)


def avec_bouton(win, fw):
    """Ajoute le bouton ↺ à la ligne du réglage `fw` (à droite) et renvoie `fw`. Il n'est actif que si le réglage a changé."""
    widget = getattr(fw, "widget", None)
    if widget is None or widget.layout() is None or fw.ctx.spec.get("widget") in SANS_BOUTON:
        return fw
    b = QToolButton()
    b.setText("↺")
    b.setAutoRaise(True)
    b.clicked.connect(lambda _=False: reinitialiser(win, fw))
    _placer(widget.layout(), b)
    fw.bouton_origine = b

    def maj(card):
        actif = a_changer(card, fw.ctx.path())
        b.setEnabled(actif)
        b.setToolTip(tr("Revenir à la valeur d'origine (celle du style ou du type).") if actif else tr("Déjà à la valeur d'origine."))
    maj(win.card)
    charger, dependances = fw.load, fw.maj_dependances
    fw.load = lambda card: (charger(card), maj(card))[0]
    fw.maj_dependances = lambda card: (dependances(card), maj(card))[0]
    return fw
