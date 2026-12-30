"""Galerie des cartes du projet."""
from __future__ import annotations

import logging
from pathlib import Path
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QPainter, QColor, QIcon, QPixmap
from PySide6.QtWidgets import QListWidgetItem, QMenu, QInputDialog
from yacm_engine import fichiers, render_card
from yacm_engine.i18n import tr
from ..couleurs_ui import AVERTISSEMENT
from ..confirmations import confirmer
from ..diagnostic import perf
from ..erreurs import afficher_erreur
from .commun import slugify

_log = logging.getLogger("yacm")


class GalerieMixin:
    """Galerie des cartes du projet."""

    def _maj_boites_application(self):
        """« Appliquer aux autres cartes » n'existe que dans un deck ; le bouton « Annuler l'application » seulement pour le deck où elle a eu lieu."""
        if hasattr(self, "apply_box"):
            self.apply_box.setVisible(self.data.project is not None)
        derniere = getattr(self, "_last_app", None)
        if hasattr(self, "b_status_undo") and (not derniere or derniere[0] != str(self.data.project)):
            self.b_status_undo.setVisible(False)

    @perf.action("rafraîchir la galerie")
    def refresh_gallery(self):
        QTimer.singleShot(0, self._show_warnings)
        self._maj_boites_application()
        self.cb_project.blockSignals(True)
        self.cb_project.clear()
        for slug, nom in self.data.projects():
            self.cb_project.addItem(nom, slug)
        if self.data.session and self.data.session["kind"] == "deck" and self.data.project is not None:
            self.cb_project.addItem("⏳ " + tr("{n}  (temporaire)", n=self.data.deck().get("nom", "")), self._cur_slug())
        if self.data.project is None:
            self.cb_project.addItem(tr("(aucun deck)"), None)
        self.cb_project.setCurrentIndex(max(0, self.cb_project.findData(self._cur_slug())))
        self.cb_project.blockSignals(False)
        sb = self.gallery.verticalScrollBar()
        # la liste est reconstruite : on garde la position de l'ascenseur. Deux rafraîchissements de suite (enregistrer puis ouvrir une autre carte)
        # ne doivent pas se la repasser à 0 : tant que la restauration différée du premier n'a pas eu lieu, on garde la position à restaurer.
        scroll = self._scroll_galerie if getattr(self, "_scroll_galerie", None) is not None else sb.value()
        self._scroll_galerie = scroll
        self.gallery.clear()
        self._thumb_queue = []
        for p in self.data.card_files():
            badge = None
            try:
                card = self.data.load_card(p)
                title = self.data.card_label(card)
                badge = self._serie_badge(card)
            except Exception:
                title = p.stem
            it = QListWidgetItem(f"{self.gallery.count() + 1}. {title or p.stem}")
            if badge:
                it.setToolTip(tr("Carte d'une série") if badge == "serie" else tr("Carte d'une série, avec des réglages propres"))
            it.setData(Qt.UserRole, str(p))
            it.setData(Qt.UserRole + 1, title or p.stem)
            it.setSizeHint(QSize(144, 228))
            key = (str(p), p.stat().st_mtime_ns)
            if key in self._thumbs:
                it.setIcon(self._thumbs[key])
            else:
                self._thumb_queue.append(p)
            self.gallery.addItem(it)
            if self.path and p.resolve() == self.path.resolve():
                sel_model = self.gallery.selectionModel()
                sel_model.blockSignals(True)                  # sinon Qt fait défiler la liste jusqu'à la carte sélectionnée
                it.setSelected(True)
                sel_model.blockSignals(False)
                self.gallery.viewport().update()
        if self._thumb_queue:
            self.thumb_timer.start()
        self._filter_gallery(self.search.text())
        sb.setValue(scroll)
        QTimer.singleShot(0, self._restaurer_scroll_galerie)  # après la mise en page différée de la liste
        QTimer.singleShot(600, self._fin_restauration_galerie)
        none = self.data.project is None
        self.welcome.setVisible(none)
        self._fill_recent_menu()
        if none:
            self._fill_recents()
            self.b_example.setVisible(bool(self.data.examples()))
        self.gallery_hint.setVisible(not none)
        self.gallery_empty.setVisible(not none and self.gallery.count() == 0)
        self.search.setEnabled(not none)
        self._update_count()

    def _restaurer_scroll_galerie(self, *_):
        """Remet l'ascenseur de la galerie à la position gardée avant la reconstruction. La mise en page de la liste n'est pas immédiate : tant
        que sa hauteur n'est pas revenue, Qt borne la valeur ; on réessaie à chaque changement de hauteur (`rangeChanged`) jusqu'à y être."""
        v = getattr(self, "_scroll_galerie", None)
        if v is None:
            return
        sb = self.gallery.verticalScrollBar()
        sb.setValue(v)
        if sb.value() == v:
            self._scroll_galerie = None

    def _fin_restauration_galerie(self):
        self._scroll_galerie = None            # au bout d'un moment, on arrête : un défilement de l'utilisateur ne doit plus être contrarié

    def _cur_slug(self):
        return self.data.project.name if self.data.project else None

    def _update_count(self):
        if self.data.project is None:
            self.lbl_count.setText("")
            return
        g = self.data.deck()["grille"]
        n, slots = self.gallery.count(), g["lignes"] * g["colonnes"]
        self.lbl_count.setText(tr("{n} carte(s) · planche {l}×{c} ({s})", n=n, l=g["lignes"], c=g["colonnes"], s=slots))

    def _gallery_reordered(self, *_):
        names = [Path(self.gallery.item(i).data(Qt.UserRole)).name for i in range(self.gallery.count())]
        self.data.set_order(names)
        for i in range(self.gallery.count()):
            it = self.gallery.item(i)
            it.setText(f"{i + 1}. {it.data(Qt.UserRole + 1)}")

    @staticmethod
    def _serie_badge(card: dict) -> str | None:
        """Pastille de la galerie : « serie » (bleue) ou « ecart » (orange : la carte a des réglages propres)."""
        meta = card.get("serie")
        if not meta or not meta.get("id"):
            return None
        return "ecart" if any(k.startswith("valeurs:") for k in meta.get("ecarts") or []) else "serie"

    def _thumb_step(self):
        if not self._thumb_queue:
            self.thumb_timer.stop()
            return
        p = self._thumb_queue.pop(0)
        try:
            card = self.data.load_card(p)
            img = render_card(card, self.data.pack, scale=0.2)
            pm = QPixmap.fromImage(img)
            badge = self._serie_badge(card)
            if badge:
                pt = QPainter(pm)
                pt.setRenderHint(QPainter.Antialiasing)
                pt.setPen(QColor("#1b1814"))
                pt.setBrush(QColor(AVERTISSEMENT if badge == "ecart" else "#5aa0f0"))
                r = max(10, pm.width() // 8)
                pt.drawEllipse(pm.width() - r - 4, 4, r, r)
                pt.end()
            icon = QIcon(pm)
            self._thumbs[(str(p), p.stat().st_mtime_ns)] = icon
            for i in range(self.gallery.count()):
                it = self.gallery.item(i)
                if it.data(Qt.UserRole) == str(p):
                    it.setIcon(icon)
                    break
        except Exception:                                      # une vignette ratée ne doit pas interrompre la file
            _log.debug("vignette non posée : %s", p, exc_info=True)

    def _filter_gallery(self, text):
        t = text.lower().strip()
        for i in range(self.gallery.count()):
            it = self.gallery.item(i)
            it.setHidden(bool(t) and t not in str(it.data(Qt.UserRole + 1)).lower())

    def _gallery_open(self, item):
        p = Path(item.data(Qt.UserRole))
        if self.path and p.resolve() == self.path.resolve():
            return
        if self.maybe_save():
            self.open_path(p)

    def _gallery_menu(self, pos):
        it = self.gallery.itemAt(pos)
        if not it:                                                        # clic dans le vide : seulement l'import
            m = QMenu(self)
            a_imp = m.addAction(tr("Importer une carte / un deck…"))
            if m.exec(self.gallery.mapToGlobal(pos)) == a_imp:
                self.action_importer_cartes()
            return
        p = Path(it.data(Qt.UserRole))
        m = QMenu(self)
        a_open = m.addAction(tr("Ouvrir"))
        a_dup = m.addAction(tr("Dupliquer"))
        a_ren = m.addAction(tr("Renommer…"))
        a_png = m.addAction(tr("Exporter…"))
        a_imp = m.addAction(tr("Importer une carte / un deck…"))
        m.addSeparator()
        row = self.gallery.row(it)
        a_up = m.addAction(tr("Déplacer vers le début  (−1)"))
        a_up.setEnabled(row > 0)
        a_dn = m.addAction(tr("Déplacer vers la fin  (+1)"))
        a_dn.setEnabled(row < self.gallery.count() - 1)
        m.addSeparator()
        a_del = m.addAction(tr("Supprimer…"))
        r = m.exec(self.gallery.mapToGlobal(pos))
        if r == a_up:
            self.gallery.move_row(row, row - 1)
            return
        if r == a_dn:
            self.gallery.move_row(row, row + 1)
            return
        if r == a_imp:
            self.action_importer_cartes()
        elif r == a_open:
            self._gallery_open(it)
        elif r == a_ren:
            self._renommer_carte(p, it.data(Qt.UserRole + 1))
        elif r == a_dup:
            self._dupliquer_carte(p)
        elif r == a_png:
            self.action_export(self.data.load_card(p), p.stem)
        elif r == a_del:
            if confirmer(self, tr("Supprimer"), tr("Supprimer définitivement « {t} » ?", t=it.data(Qt.UserRole + 1))):
                self.data.delete_card(p)
                if self.path and p.resolve() == self.path.resolve():
                    self.path = None
                    self.dirty = True
                    self._update_title()
                self.refresh_gallery()

    def _dupliquer_carte(self, p: Path) -> None:
        card = self.data.copie_de(self.data.load_card(p))
        self.data.set_card_title(card, self.data.card_title(card) + " (copie)")
        if self.data.card_nom(card):
            card["nom"] = self.data.card_nom(card) + " (copie)"
        self.data.save_card(card, self._unique_path(slugify(self.data.card_title(card))))
        self.refresh_gallery()

    def _renommer_carte(self, p: Path, actuel: str):
        """Renomme une carte du deck : seul son nom visible change (galerie, nom d'export) ; sa place et son fichier restent."""
        ouverte = bool(self.path and p.resolve() == self.path.resolve())
        if ouverte and self.dirty and not self.maybe_save():
            return
        nom, ok = QInputDialog.getText(self, tr("Renommer la carte"),
                                       tr("Nom de la carte (laissez vide pour reprendre son titre) :"), text=self.data.card_nom(self.data.load_card(p)) or actuel)
        if not ok:
            return
        try:
            if not self.data.renommer_carte(p, nom):
                return
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Renommage impossible"), exc)
            return
        if ouverte:                                       # l'éditeur affiche l'état enregistré : on le recharge pour ne pas écraser le nouveau nom
            self.card = self.data.load_card(p)
            self.dirty = False
            self._hist_reset()
            self._update_undo_actions()
            self._update_title()
        self.refresh_gallery()
        self._flash(tr("Carte renommée"))

    # ================================================================== fichiers
    def _unique_path(self, slug: str) -> Path:
        base = self.data.project
        return fichiers.nom_libre(base, slug)
