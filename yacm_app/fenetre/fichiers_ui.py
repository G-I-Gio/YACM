"""Fichiers : ouvrir, enregistrer, dupliquer, fermer."""
from __future__ import annotations

import copy
import logging
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog, QMessageBox
from yacm_engine.i18n import tr
from ..workspace import CARD_EXT, CARD_EXTS, DECK_EXT, DECK_EXTS
from ..dialogs import SaveOptionsDialog
from ..diagnostic import perf
from ..erreurs import afficher_erreur
from ..geometrie import memoriser
from .commun import slugify

_log = logging.getLogger("yacm")


class FichiersUiMixin:
    """Fichiers : ouvrir, enregistrer, dupliquer, fermer."""

    def maybe_save(self) -> bool:
        if not self.dirty:
            return True
        r = QMessageBox.question(self, tr("Modifications non enregistrées"),
                                 tr("Enregistrer la carte en cours avant de continuer ?"),
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if r == QMessageBox.Cancel:
            return False
        if r == QMessageBox.Save:
            return bool(self.action_save())
        return True

    def _load_into_ui(self, card, path, editeur=None):
        self.card = card
        self.path = path
        self.editeur = editeur                      # mode éditeur de type : {"type", "variante"} ; toute autre ouverture le quitte
        if editeur is None:
            self.data.fin_edition()
        self._maj_bandeau()
        self.dirty = False
        self.sel = None
        self.preview.sel = None
        self._ouverture = copy.deepcopy(card) if path is not None else None       # référence de « Appliquer à d'autres cartes »
        if path is not None:
            self.data.journal_note(path, card, tr("État à l'ouverture"))
        self._hist_reset()
        self._update_undo_actions()
        self.sync_ui()
        self.schedule_render()

    @perf.action("ouvrir un fichier")
    def open_path(self, p: Path):
        try:
            card = self.data.load_card(p)
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Ouverture impossible"), exc)
            return
        self._load_into_ui(card, p)
        self.refresh_gallery()

    @perf.action("nouvelle carte")
    def action_new(self, style_id=None):
        if not self.maybe_save():
            return
        sid = style_id or (self.card.get("style_origine") or {}).get("id")
        self._load_into_ui(self.data.new_card(sid), None)
        self.gallery.clearSelection()

    @perf.action("enregistrer la carte")
    def action_save(self):
        if getattr(self, "editeur", None):
            return self._enregistrer_modele()
        if not self._ensure_project():
            return False
        if self.path is None:
            self.path = self._unique_path(slugify(self.data.card_title(self.card)))
        go, changes, portee = self._series_scope()
        if not go:
            return False
        if portee:
            n = self.data.save_series_edit(self.card, self.path, changes, portee)
            if n:
                self._thumbs.clear()
                self._flash(tr("{n} autre(s) carte(s) de la série mise(s) à jour", n=n))
        else:
            with self.data.journaled(tr("Enregistrement"), [self.path]):
                self.data.save_card(self.card, self.path)
        if self.data.session and self.data.session["kind"] == "card":      # carte venue d'un fichier : ses ressources suivent le projet
            self.data.carry_assets(self.card, self.data.project)
            self.data.end_session(keep_project=True)
        self.dirty = False
        self._update_title()
        self.refresh_gallery()
        self.refresh_history()
        self._flash(tr("Carte enregistrée dans le projet « {deck} »", deck=self.data.deck()["nom"]))
        return True

    @perf.action("enregistrer le projet")
    def action_save_deck(self):
        """Enregistre le deck : la carte en cours (modifiée, ou neuve même sans modification) est enregistrée au passage ; un deck temporaire est importé dans vos projets."""
        if self.data.project is None:
            self.action_save()                                         # nom du deck, puis choix « importer / rester temporaire »
            return
        if getattr(self, "editeur", None):
            self._enregistrer_modele()
            return
        s = self.data.session
        if s and s["kind"] == "deck":
            s["asked"] = True                                          # la demande est explicite : pas de seconde question
        if (self.dirty or self.path is None) and not self.action_save():           # une carte neuve, même intacte, entre dans le deck
            return
        if s and s["kind"] == "deck":
            self._import_session()
        else:
            self.data.save_deck(self.data.deck())
            self._flash(tr("Projet « {n} » enregistré", n=self.data.deck()["nom"]))
        self.refresh_gallery()
        self._update_title()

    def action_open_file(self):
        """Ouvre un .yacmcard ou un .yacmdeck. Un fichier peut demander un autre pack (installé, ou embarqué dans le fichier)."""
        if not self.maybe_save():
            return
        base = self.data.project or (self.data.user / "PROJETS")
        f, _ = QFileDialog.getOpenFileName(self, tr("Ouvrir une carte ou un deck depuis un fichier"), str(base),
                                           tr("Carte ou deck") + " (" + " ".join("*" + e for e in CARD_EXTS + DECK_EXTS) + ")")
        if f:
            self.open_any(Path(f))

    def open_any(self, p: Path):
        try:
            chk = self.data.check_file(p)
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Ouverture impossible"), exc)
            return
        if not self._prepare_pack(chk, p):
            return
        if not self._leave_session():
            return
        if chk["contenu"].get("genre") == "deck":
            try:
                self.data.start_deck_session(p)
            except Exception as exc:
                _log.exception("exception rattrapée")
                afficher_erreur(self, tr("Ouverture impossible"), exc)
                return
            self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
            self.refresh_gallery()
            self.data.add_recent("fichier", str(p.resolve()), p.name)
            self._flash(tr("Deck « {n} » ouvert en session temporaire : « Enregistrer » propose de l'importer", n=self.data.deck()["nom"]))
            return
        projets = (self.data.user / "PROJETS").resolve()
        if p.resolve().parent.parent == projets:
            if p.parent.resolve() != (self.data.project or Path()).resolve():
                self.data.open_project(p.parent.name)
            self.open_path(p)
            self.refresh_gallery()
            return
        try:
            self.data.start_card_session(p)
            card = self.data.load_card(p)
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Ouverture impossible"), exc)
            return
        self._load_into_ui(card, None)
        self.data.add_recent("fichier", str(p.resolve()), p.name)
        self._update_title()
        self._flash(tr("Carte chargée depuis « {f} » : rien n'est importé ; « Enregistrer dans le deck » l'ajoute au deck", f=p.name))

    def action_close(self):
        """Ferme le deck / fichier en cours et revient à l'accueil (un projet n'est pas supprimé)."""
        if not self.maybe_save() or not self._leave_session():
            return
        self.data.close_project()
        self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
        self.refresh_gallery()
        self._flash(tr("Deck fermé"))

    def _cible_enregistrer_sous(self) -> str:
        c = self.data.config().get("enregistrer_sous", "carte")
        return c if c in ("carte", "projet") else "carte"

    def action_save_as(self, *_):
        """Écrit la carte seule (.yacmcard) ou tout le projet (.yacmdeck) dans un fichier, en pack minimal ou complet.
        Le projet n'est pas modifié ; la cible et le niveau choisis sont retenus pour la prochaine fois."""
        if self.data.project is None:
            self.data.set_config("enregistrer_sous", "carte")
        opt = SaveOptionsDialog(self.data, tr("Enregistrer sous"), self, cible=self._cible_enregistrer_sous(),
                                projet_possible=self.data.project is not None)
        if not opt.exec():
            return False
        cible = opt.cible_choisie()
        emb = opt.choice()
        if self.data.project is not None:
            self.data.set_config("enregistrer_sous", cible)
        return self._enregistrer_carte_sous(emb) if cible == "carte" else self._enregistrer_projet_sous(emb)

    def _enregistrer_carte_sous(self, emb):
        start = (self.data.project or (self.data.user / "PROJETS")) / (slugify(self.data.card_title(self.card)) + CARD_EXT)
        f, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer la carte sous"), str(start), tr("Carte") + f" (*{CARD_EXT})")
        if not f:
            return False
        p = Path(f)
        if p.suffix.lower() not in CARD_EXTS:
            p = p.with_suffix(CARD_EXT)
        self.data.write_copy(self.card, p, emb)
        self._flash(tr("Carte enregistrée : {f} (le projet n'a pas changé)", f=p))
        return True

    def _enregistrer_projet_sous(self, emb):
        if self.dirty and QMessageBox.question(self, tr("Enregistrer le projet sous"), tr("Enregistrer d'abord la carte en cours dans le projet ?"),
                                               QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes) == QMessageBox.Yes:
            self.action_save()
        start = self.data.user / "EXPORTS" / (slugify(self.data.deck()["nom"]) + DECK_EXT)
        f, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer le projet sous"), str(start), tr("Deck") + f" (*{DECK_EXT})")
        if not f:
            return False
        p = Path(f)
        if p.suffix.lower() not in DECK_EXTS:
            p = p.with_suffix(DECK_EXT)
        try:
            n = self.data.export_deck_file(p, emb)
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Enregistrement impossible"), exc)
            return False
        self._flash(tr("Deck enregistré : {f} ({n} carte(s))", f=p, n=n))
        return True

    def action_duplicate(self):
        if not self._ensure_project():
            return
        card = self.data.copie_de(self.card)
        self.data.set_card_title(card, self.data.card_title(card) + " (copie)")
        if self.data.card_nom(card):
            card["nom"] = self.data.card_nom(card) + " (copie)"
        p = self._unique_path(slugify(self.data.card_title(card)))
        self.data.save_card(card, p)
        if self.maybe_save():
            self.open_path(p)

    def action_about(self, *_):
        from PySide6.QtCore import qVersion
        from ..version import version
        pk = self.data.pack
        box = QMessageBox(self)
        box.setWindowTitle(tr("À propos de YACM"))
        box.setIcon(QMessageBox.Information)
        box.setText("<b>YACM — Yet Another Card Maker</b><br>" + tr("Version {v}", v=version()))
        box.setInformativeText(
            tr("Éditeur de cartes pour jeux de plateau (PySide6, Qt {q}). Pack actif : {p} {pv}.", q=qVersion(), p=pk.manifest.get("nom") or pk.manifest.get("id", "?"),
               pv=pk.manifest.get("version", "")) + "\n\n"
            + tr("Le code de ce logiciel est écrit par une intelligence artificielle, sous supervision humaine. "
                 "Toutes les fonctionnalités sont systématiquement contrôlées par un humain."))
        box.setStandardButtons(QMessageBox.Ok)
        box.exec()

    def action_aide(self, page: str = "index.md"):
        """Ouvre une page de la documentation (dossier `docs/` du logiciel) avec l'application associée aux fichiers .md ; à défaut, le dossier."""
        racine = Path(getattr(self.data, "root", ".")) / "docs"
        cible = racine / page
        if not cible.exists():
            QMessageBox.information(self, tr("Aide"), tr("La documentation est introuvable : le dossier « docs » doit se trouver à côté du logiciel."))
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(cible))):
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(racine)))

    def action_open_data(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.data.user)))

    def action_reload(self):
        self.data.reload()
        self._thumbs.clear()
        self.panels.type_id = None                     # panneaux reconstruits (modules / types rechargés)
        self.o_font.fill()
        self.sync_ui()
        self.refresh_gallery()
        self.schedule_render()
        msg = tr("Ressources rechargées")
        if self.data.errors:
            msg += "  ⚠ " + " · ".join(self.data.errors)
        self._flash(msg, warn=bool(self.data.errors))

    def closeEvent(self, e):
        if self.maybe_save() and self._leave_session():
            self.secours_timer.stop()
            self.data.secours.effacer()                         # fermeture normale : rien à récupérer
            memoriser(self, self.data, "principale")
            e.accept()
        else:
            e.ignore()
