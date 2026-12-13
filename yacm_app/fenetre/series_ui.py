"""Séries, application à d'autres cartes et exports."""
from __future__ import annotations

import logging
from pathlib import Path
from PySide6.QtWidgets import QFileDialog, QMessageBox, QInputDialog
from yacm_engine.i18n import tr
from ..dialogs import ExportDialog, SerieDialog, SeriePorteeDialog
from yacm_engine import render_card
from yacm_engine.draw import strip_markup
from ..appliquer_dialog import ApplyToCardsDialog
from ..diagnostic import perf
from ..erreurs import afficher_erreur

_log = logging.getLogger("yacm")


class SeriesUiMixin:
    """Séries, application à d'autres cartes et exports."""

    def _series_scope(self) -> tuple[bool, list, str | None]:
        """Carte d'une série modifiée ? → (continuer, réglages modifiés, portée « toutes » | « seule » | None)."""
        meta = self.card.get("serie") or {}
        if not meta.get("id") or self.path is None or not self.path.exists() or not self.data.serie_infos(meta["id"]):
            return True, [], None
        try:
            old = self.data.load_card(self.path)
        except Exception:
            return True, [], None
        ch = self.data.series_changes(old, self.card)
        if not ch:
            return True, [], None
        if self.data.serie_portee:
            return True, ch, self.data.serie_portee
        n = max(0, len(self.data.serie_members(meta["id"])) - 1)
        dlg = SeriePorteeDialog(len(ch), n, self)
        if not dlg.exec() or dlg.choice is None:
            return False, ch, None
        if dlg.chk.isChecked():
            self.data.serie_portee = dlg.choice
        return True, ch, dlg.choice

    def action_series(self):
        if self.data.serie_def(self.card.get("type")) is None:
            QMessageBox.information(self, tr("Série de cartes"), tr("Ce type de carte ne se génère pas en série (essayez « Dos de carte (VALEUR) »)."))
            return
        if self.data.project is None:         # pas de deck : la série vit dans un nouveau deck TEMPORAIRE (importé à l'enregistrement)
            n, ok = QInputDialog.getText(self, tr("Nouveau deck"), tr("Nom du deck :"), text=tr("Mon deck"))
            if not ok or not n.strip():
                return
            self.data.start_new_deck_session(n.strip())
            self.refresh_gallery()
            self._flash(tr("Deck « {n} » créé en session temporaire : il sera dans vos projets quand vous l'enregistrerez", n=n.strip()))
        dlg = SerieDialog(self.data, self.card, self)
        if not dlg.exec():
            return
        try:
            res = self.data.generate_series(self.card, dlg.lignes, dlg.nom_serie(), dlg.orphelines)
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Série de cartes"), exc)
            return
        self._thumbs.clear()
        self.refresh_gallery()
        self.refresh_history()
        self._flash(tr("Série : {c} carte(s) créée(s), {i} déjà présente(s), {k} conservée(s), {s} supprimée(s)",
                       c=res["creees"], i=res["ignorees"], k=res["conservees"], s=res["supprimees"]))

    def action_apply_cards(self, scope: str = "deck"):
        """Applique des réglages de la carte ouverte à d'autres cartes du deck (fenêtre de choix, journalisé, annulable)."""
        if self.data.project is None and not self._ensure_project():
            return
        others = [f for f in self.data.card_files() if not self.path or f.resolve() != Path(self.path).resolve()]
        if not others:
            QMessageBox.information(self, tr("Appliquer"), tr("Le deck ne contient pas d'autre carte."))
            return
        if self.path is None and not self.action_save():
            return
        dlg = ApplyToCardsDialog(self, scope)
        if not dlg.exec():
            return
        keys, targets, opt = dlg.keys(), dlg.targets(), dlg.options()
        try:
            rep = self.data.apply_to_cards(self.card, self.path, keys, targets, tr("Appliquer : {n} réglage(s) à {m} carte(s)", n=len(keys), m=len(targets)), **opt)
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Appliquer"), exc)
            return
        self.dirty = False
        self._update_title()
        self._thumbs.clear()
        self.refresh_gallery()
        self.refresh_history()
        self.serie_box.refresh()
        self.panels.mark_ecarts(self.card)
        msg = tr("{n} carte(s) modifiée(s)", n=len(rep["modifiees"]))
        if rep["protegees"]:
            msg += tr(" · {n} réglage(s) protégé(s) par un réglage propre", n=len(rep["protegees"]))
        self._flash(msg)
        if rep["operation"] is not None:
            self._last_app = (str(self.data.project), rep["operation"])
            self.b_status_undo.setText(tr("↩ Annuler l'application ({n} carte(s))", n=len(rep["modifiees"])))
            self.b_status_undo.setVisible(True)
        if rep["protegees"]:
            noms = sorted({n for n, _ in rep["protegees"]})
            QMessageBox.information(self, tr("Appliquer"), msg + "\n\n" + tr("Cartes protégées :") + "\n" + "\n".join(noms))

    def action_undo_application(self):
        if not self._last_app or self._last_app[0] != str(self.data.project):
            self.b_status_undo.setVisible(False)
            return
        if self.dirty and QMessageBox.question(self, tr("Annuler l'application"), tr("Les modifications non enregistrées de la carte ouverte seront perdues. Continuer ?"),
                                               QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
            return
        try:
            res = self.data.undo_op(self._last_app[1])
        except Exception as exc:
            afficher_erreur(self, tr("Annuler l'application"), exc)
            return
        self._last_app = None
        self.b_status_undo.setVisible(False)
        self._thumbs.clear()
        if self.path is not None and self.path.exists():
            self._load_into_ui(self.data.load_card(self.path), self.path)
        self.refresh_gallery()
        msg = tr("Application annulée : {n} carte(s) restaurée(s)", n=len(res["restaurer"]))
        if res["conserver"]:
            msg += tr(" ; {n} conservée(s) car modifiée(s) depuis", n=len(res["conserver"]))
        self._flash(msg)

    def action_release_series(self, key: str):
        """Rend un réglage propre à cette carte à la série (il reprend la valeur du modèle)."""
        meta = self.card.get("serie") or {}
        info = self.data.serie_infos(meta.get("id"))
        if not info:
            return
        self.data._field_set(self.card, key, self.data._field_get(info["modele"], key))
        meta["ecarts"] = [k for k in meta.get("ecarts", []) if k != key]
        self.dirty = True
        self.sync_ui()
        self.schedule_render()

    def action_realign_series(self):
        try:
            new = self.data.realign_series_card(self.card)
        except Exception as exc:
            QMessageBox.information(self, tr("Série de cartes"), str(exc))
            return
        self.card = new
        self.dirty = True
        self.sync_ui()
        self.schedule_render()
        self._flash(tr("Carte remise en conformité avec la série : « Enregistrer » pour l'écrire"))

    @perf.action("exporter la série")
    def action_export_series(self):
        sid = (self.card.get("serie") or {}).get("id")
        members = self.data.serie_members(sid)
        if not members:
            QMessageBox.information(self, tr("Série de cartes"), tr("Cette carte ne fait pas partie d'une série enregistrée."))
            return
        d = QFileDialog.getExistingDirectory(self, tr("Dossier d'export de la série"), str(self.data.user))
        if not d:
            return
        for f, c in members:
            stem = (c.get("serie") or {}).get("fichier") or f.stem
            render_card(c, self.data.pack).save(str(Path(d) / f"{stem}.png"), "PNG")
        self._flash(tr("{n} PNG exporté(s) dans {d}", n=len(members), d=d))

    def action_export_impression(self, *_):
        if self.data.project is None:
            QMessageBox.information(self, tr("Export impression"), tr("Ouvrez ou créez un projet : l'impression part des cartes d'un projet."))
            return
        if self.dirty and QMessageBox.question(self, tr("Exporter"), tr("Enregistrer la carte en cours avant d'exporter ?"),
                                               QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes) == QMessageBox.Yes:
            self.action_save()
        from ..dialog_impression import ImpressionDialog
        ImpressionDialog(self.data, self).exec()

    @perf.action("exporter une image")
    def action_export(self, card=None, stem=None):
        card = card if isinstance(card, dict) else self.card
        if stem is None:
            stem = self.path.stem if self.path else strip_markup(self.data.card_title(self.card)) or "carte"
        if self.dirty and QMessageBox.question(self, tr("Exporter"), tr("Enregistrer la carte en cours avant d'exporter ?"),
                                               QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes) == QMessageBox.Yes:
            self.action_save()
        ExportDialog(self.data, self.data.card_files(), card, stem, self).exec()
        self._update_count()
