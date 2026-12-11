"""Liste de choix alimentée par une collection : le bouton « Gérer… » à côté de la liste déroulante de la carte, et l'entrée masquée que la carte garde."""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QToolButton

from yacm_engine.i18n import tr


def valeurs_utilisees(data, carte_ouverte: dict) -> set:
    """Toutes les valeurs écrites dans la carte ouverte et dans celles du projet / du dossier : sert à refuser de supprimer une entrée de collection utilisée."""
    cartes = [carte_ouverte]
    for f in data.card_files():
        try:
            cartes.append(data.load_card(f))
        except (OSError, ValueError):
            continue
    return {v for c in cartes for x in (c.get("valeurs") or {}).values() for v in _chaines(x)}


def _chaines(x):
    """Les textes d'une valeur de carte, même rangés dans une liste de symboles ou dans les blocs d'un conteneur (listes et dictionnaires imbriqués)."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for y in x:
            yield from _chaines(y)
    elif isinstance(x, dict):
        for y in x.values():
            yield from _chaines(y)


def collection_de(options: list) -> str | None:
    """L'identifiant de la collection qui fournit ces options (None si la liste est écrite dans le type)."""
    return next((o["collection"] for o in options if isinstance(o, dict) and o.get("collection")), None)


def bouton_gerer(choix, options: list) -> QToolButton | None:
    """Le bouton qui ouvre la fenêtre de la collection (None si la liste n'en vient pas, ou si le pack n'a pas de dossier utilisateur pour les écarts)."""
    cid = collection_de(options)
    pack = choix.ctx.data.pack
    if cid is None or not pack.user or choix.ctx.spec.get("gestion_collection") is False:
        return None
    droits = pack.collection(cid)["droits"] if pack.collection(cid) else {}
    if not any(droits.values()):                                              # le pack n'autorise rien : le bouton ne servirait qu'à lire
        return None
    b = QToolButton()
    b.setText("…")
    b.setToolTip(tr("Gérer la collection : ajouter, modifier, masquer ou réordonner ses entrées"))
    b.clicked.connect(lambda: _gerer(choix, cid))
    return b


def _gerer(choix, cid: str) -> None:
    from .dialogs.collection_dialog import CollectionDialog
    win = choix.ctx.win
    dlg = CollectionDialog(choix.ctx.data.pack, cid, win, utilisees=lambda: valeurs_utilisees(win.data, win.card), data=choix.ctx.data)
    dlg.exec()
    if dlg.choisie:                                                           # l'entrée qu'on vient d'ajouter est choisie sur la carte
        choix.put(win.card, dlg.choisie)
        win.commit("collection:" + cid)
    if dlg.modifiee() or dlg.choisie:
        QTimer.singleShot(0, lambda: _rafraichir(win))                        # après la fermeture : les panneaux se reconstruisent (le bouton qui a été cliqué disparaît)


def _rafraichir(win) -> None:
    win.sync_ui()
    win.schedule_render()
    win.refresh_gallery()


class ChoixMasqueesMixin:
    """Pour la liste déroulante d'une carte : une entrée masquée n'est plus proposée, mais la carte qui l'a déjà choisie la garde (« … (masquée) »)."""

    def _indice_valeur(self, valeur) -> int:
        """Indice de `valeur` dans la liste ; une entrée masquée choisie par la carte est ajoutée à la liste, une valeur inconnue donne la première."""
        extra = getattr(self, "_extra", None)
        i = self.combo.findData(extra) if extra is not None else -1
        if i >= 0 and str(extra) != str(valeur):                                  # l'entrée masquée ajoutée pour une autre carte
            self.combo.blockSignals(True)
            self.combo.removeItem(i)
            self.combo.blockSignals(False)
            self._extra = None
        i = self.combo.findData(valeur)
        return i if i >= 0 else self._ajouter_masquee(valeur)

    def _ajouter_masquee(self, valeur) -> int:
        masquee = next((o for o in self._tous if o.get("masque") and str(o.get("valeur")) == str(valeur)), None)
        if masquee is None:
            return 0
        self._pix.setdefault(masquee["valeur"], masquee.get("image"))
        self._extra = masquee["valeur"]
        self.combo.addItem(tr("{n} (masquée)", n=tr(str(masquee.get("libelle", masquee["valeur"])))), masquee["valeur"])
        return self.combo.count() - 1
