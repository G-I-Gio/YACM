"""Historique, annuler/rétablir et sauvegarde de secours."""
from __future__ import annotations

import logging
import copy
import time
from PySide6.QtWidgets import QMessageBox
from yacm_engine.i18n import tr


class HistoriqueMixin:
    """Historique, annuler/rétablir et sauvegarde de secours."""

    # ================================================================== historique (annuler / rétablir)
    def _hist_flush(self):
        """Écrit dans l'historique l'état courant d'un geste en cours (copie différée par `commit`)."""
        if getattr(self, "_hist_stale", False):
            self._hist_stale = False
            self.hist[self.hpos] = copy.deepcopy(self.card)

    def _hist_reset(self):
        self._hist_stale = False
        self.hist = [copy.deepcopy(self.card)]
        self.hpos = 0
        self._hkey, self._htime = None, 0.0

    def commit(self, key: str | None = None):
        """À appeler après toute modification de self.card."""
        self.mark_dirty()
        now = time.monotonic()
        if key and key == self._hkey and now - self._htime < 0.4 and self.hpos > 0:
            self._hist_stale = True                         # même geste : la copie de l'historique se fait au prochain rendu (pas à chaque mouvement)
            self._htime = now
            self._update_undo_actions()
            self.schedule_render()
            return
        self._hist_stale = False
        snap = copy.deepcopy(self.card)
        del self.hist[self.hpos + 1:]
        self.hist.append(snap)
        self.hpos += 1
        if len(self.hist) > 150:
            self.hist.pop(0)
            self.hpos -= 1
        self._hkey, self._htime = key, now
        self._update_undo_actions()
        self.schedule_render()

    def _update_undo_actions(self):
        self.act_undo.setEnabled(self.hpos > 0)
        self.act_redo.setEnabled(self.hpos < len(self.hist) - 1)

    def action_undo(self):
        self._hist_flush()
        if self.hpos > 0:
            self.hpos -= 1
            self._restore()

    def action_redo(self):
        self._hist_flush()
        if self.hpos < len(self.hist) - 1:
            self.hpos += 1
            self._restore()

    def _restore(self):
        self.card = copy.deepcopy(self.hist[self.hpos])
        self._hkey = None
        if self.sel and not self.geom_of(self.sel):
            self.sel = None
        self.mark_dirty()
        self.sync_ui()
        self._update_undo_actions()
        self.schedule_render()

    def refresh_history(self):
        if hasattr(self, "history_panel") and self.tabs.currentIndex() == 3:
            self.history_panel.refresh()

    def sauvegarde_secours(self):
        """Copie de la carte ouverte si elle est modifiée et non enregistrée ; efface la copie sinon. Jamais d'erreur visible."""
        sec = self.data.secours
        if not sec.principale:
            return
        if not self.dirty:
            sec.effacer()
            return
        try:
            deck = self.data.project.name if self.data.project is not None and self.data.project.parent.name == "PROJETS" else None
            sec.ecrire(self.card, self.data.card_title(self.card), deck, self.path.name if self.path else None)
        except Exception:
            logging.getLogger("yacm").exception("sauvegarde de secours")

    def _proposer_recuperation(self):
        """Arrêt anormal précédent : la dernière carte modifiée et non enregistrée est proposée à la restauration."""
        d = self.data.secours.lire()
        if d is None:
            return
        quand = time.strftime("%d/%m/%Y %H:%M", time.localtime(d.get("date") or 0))
        r = QMessageBox.question(self, tr("Récupération"),
                                 tr("YACM ne s'est pas fermé normalement. Une carte non enregistrée a été retrouvée :\n« {t} » ({q}).\n\nLa rouvrir ?",
                                    t=d.get("titre") or tr("sans titre"), q=quand),
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        self.data.secours.effacer()
        if r != QMessageBox.Yes:
            return
        try:
            deck = d.get("deck")
            if deck and (self.data.user / "PROJETS" / deck).is_dir():
                self.data.open_project(deck)
                self.refresh_gallery()
            card = self.data._complete(d["carte"])
            chemin = None
            if d.get("fichier") and self.data.project is not None and (self.data.project / d["fichier"]).exists():
                chemin = self.data.project / d["fichier"]
            self._load_into_ui(card, chemin)
            self.dirty = True                                   # à enregistrer : la carte n'est pas encore dans le deck
            self._update_title()
        except Exception as exc:
            logging.getLogger("yacm").exception("restauration impossible")
            QMessageBox.warning(self, tr("Récupération"), tr("La carte n'a pas pu être rouverte : {e}", e=str(exc)))
