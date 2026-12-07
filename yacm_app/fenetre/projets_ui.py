"""Projets : menu, changement, exemples."""
from __future__ import annotations

import logging
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtGui import QCursor, QDesktopServices
from PySide6.QtWidgets import QMenu, QMessageBox, QInputDialog
from yacm_engine.i18n import tr
from ..dialogs import ProjectsDialog
from ..erreurs import afficher_erreur

_log = logging.getLogger("yacm")


class ProjetsUiMixin:
    """Projets : menu, changement, exemples."""

    def _conflits_palettes(self):
        """À l'ouverture d'un projet : pour chaque dégradé qui existe chez moi et dans le fichier avec un contenu différent, on demande laquelle des versions garder."""
        from ..dialogs import ConflitDegradeDialog, ConflitProfilDialog
        self._trancher(self.data.conflits_degrades(), ConflitDegradeDialog, self.data.resoudre_conflit_degrade)
        self._trancher(self.data.conflits_profils(), ConflitProfilDialog, self.data.resoudre_conflit_profil)

    def _trancher(self, liste: list, dialogue, resoudre) -> None:
        """Pose la question de chaque conflit (une réponse peut valoir pour tous) et applique le choix ; « Plus tard » ne tranche rien."""
        sur_tous = None
        for i, c in enumerate(liste):
            choix = sur_tous
            if choix is None:
                dlg = dialogue(c, len(liste) - i - 1, self)
                if not dlg.exec():
                    continue                                   # « Plus tard » : la question reviendra à la prochaine ouverture
                choix = dlg.choix
                sur_tous = choix if dlg.pour_tous() else None
            resoudre(c["id"], choix)

    def _propagation_palettes(self, did: str):
        """Un de mes dégradés vient de changer pour les cartes du projet : la carte ouverte (en mémoire) et la galerie suivent aussitôt."""
        from yacm_engine import references_palettes as refs
        if refs.remplacer(self.card, did, self.data.peinture_degrade(did)):
            self.sync_ui()
            self.schedule_render()
        self.refresh_gallery()

    def _project_chosen(self, i):
        slug = self.cb_project.itemData(i)
        if slug is None or slug == self._cur_slug() or not self.maybe_save() or not self._leave_session():
            self.cb_project.setCurrentIndex(max(0, self.cb_project.findData(self._cur_slug())))
            return
        self.data.open_project(slug)
        self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
        self.refresh_gallery()

    def _project_menu(self):
        m = QMenu(self)
        a_lib = m.addAction(tr("Bibliothèque de projets…"))
        m.addSeparator()
        a_new = m.addAction(tr("Nouveau deck…"))
        a_close = m.addAction(tr("Fermer le deck"))
        a_close.setEnabled(self.data.project is not None)
        a_ren = m.addAction(tr("Renommer ce deck…"))
        a_ren.setEnabled(self.data.project is not None)
        a_dir = m.addAction(tr("Ouvrir le dossier du deck"))
        a_dir.setEnabled(self.data.project is not None)
        sous = m.addMenu(tr("Langue des cartes"))
        sous.setToolTip(tr("Langue des textes imprimés sur les cartes de ce deck (par défaut : celle de l'interface)"))
        sous.setEnabled(self.data.project is not None)
        langues = self._remplir_langues_cartes(sous)
        m.addSeparator()
        a_ex = m.addAction(tr("Ouvrir le deck exemple"))
        a_ex.setEnabled(bool(self.data.examples()))
        r = m.exec(self.cb_project.mapToGlobal(self.cb_project.rect().bottomLeft()))
        if r == a_lib:
            self.action_projects()
        elif r == a_new:
            self._new_deck()
        elif r == a_close:
            self.action_close()
        elif r == a_dir and self.data.project is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.data.project)))
        elif r in langues:
            self._set_langue_cartes(langues[r])
        elif r == a_ex:
            self._open_example()
        elif r == a_ren:
            n, ok = QInputDialog.getText(self, tr("Renommer le deck"), tr("Nom du deck :"), text=self.data.deck()["nom"])
            if ok and n.strip():
                self.data.rename_project(n.strip())
                self.refresh_gallery()

    def _remplir_langues_cartes(self, menu) -> dict:
        """« Automatique » (la langue de l'interface) puis une entrée cochable par langue que le pack fournit ; renvoie {action: code}."""
        noms = {e["code"]: e["nom"] for e in self.data.pack.langues()}
        choisie, actions = self.data.langue_choisie(), {}
        eff = self.data.langue_cartes() or "fr"
        auto = menu.addAction(tr("Automatique (langue de l'interface : {l})", l=noms.get(eff, eff)))
        auto.setCheckable(True)
        auto.setChecked(choisie is None)
        actions[auto] = "auto"
        menu.addSeparator()
        for e in self.data.pack.langues():
            a = menu.addAction(e["nom"] + (" " + tr("(à relire)") if e["etat"] == "a_relire" else " " + tr("(partielle)") if e["etat"] == "partielle" else ""))
            a.setCheckable(True)
            a.setChecked(e["code"] == choisie)
            actions[a] = e["code"]
        return actions

    def _set_langue_cartes(self, code: str):
        """Change la langue d'impression des cartes du deck (« auto » : suit l'interface) : la carte ouverte, la galerie et l'aperçu suivent."""
        self.data.set_langue_cartes(code)
        self.data._langue_du_projet(self.card)
        self.refresh_gallery()
        self.schedule_render()
        noms = {e["code"]: e["nom"] for e in self.data.pack.langues()}
        lg = self.data.langue_cartes() or "fr"
        self._flash(tr("Cartes de ce deck : {l}", l=noms.get(lg, lg)) + (" " + tr("(automatique)") if code == "auto" else ""))

    def _switch_project(self, slug: str):
        self.data.open_project(slug)
        self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
        self.refresh_gallery()

    def _new_deck(self, *_):
        n, ok = QInputDialog.getText(self, tr("Nouveau deck"), tr("Nom du deck :"))
        if ok and n.strip() and self.maybe_save() and self._leave_session():
            self.data.start_new_deck_session(n.strip())
            self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
            self.refresh_gallery()
            self._flash(tr("Deck « {n} » créé en session temporaire : il sera dans vos projets quand vous l'enregistrerez", n=n.strip()))

    def _open_example(self, *_):
        ex = self.data.examples()
        if not ex:
            return
        slug = ex[0][0]
        if len(ex) > 1:
            m = QMenu(self)
            acts = {m.addAction(nom): sl for sl, nom in ex}
            r = m.exec(QCursor.pos())
            if r is None:
                return
            slug = acts[r]
        if self.maybe_save() and self._leave_session():
            self.data.start_example_session(slug)
            self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
            self.refresh_gallery()
            self._flash(tr("Deck exemple ouvert en session temporaire : rien n'est enregistré tant que vous ne l'importez pas"))

    def _ensure_project(self) -> bool:
        """Un deck est nécessaire pour enregistrer : on propose d'en créer un."""
        if self.data.project is not None:
            return self._ask_session_save()
        n, ok = QInputDialog.getText(self, tr("Nouveau deck"), tr("Nom du deck :"), text=tr("Mon deck"))
        if not ok or not n.strip():
            return False
        self.data.start_new_deck_session(n.strip())                 # le deck naît temporaire : rien n'est créé dans PROJETS sans votre accord
        self.refresh_gallery()
        if self._ask_session_save():                                # « Enregistrer dans mes projets » ou « Rester en session temporaire »
            return True
        self.data.close_project()
        self.refresh_gallery()
        return False

    def action_projects(self):
        """Bibliothèque de projets : l'ouverture / création / import passent par les mêmes chemins que le reste (sessions, enregistrement)."""
        if not self.maybe_save():
            return
        dlg = ProjectsDialog(self.data, self)
        dlg.exec()
        act = dlg.action
        if act is None:                                     # renommer / supprimer… ont pu toucher au deck ouvert
            self.refresh_gallery()
            return
        kind, arg = act
        if kind == "open":
            if arg == self._cur_slug() or not self._leave_session():
                self.refresh_gallery()
                return
            self.data.open_project(arg)
            self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
            self.refresh_gallery()
        elif kind == "new":
            self._new_deck()
        elif kind == "import":
            self._import_into_library(Path(arg))

    def _import_into_library(self, p: Path):
        """Depuis la bibliothèque : un .yacmdeck est importé définitivement comme nouveau projet (on propose ensuite de l'ouvrir) ;
        une carte seule n'est pas un projet : elle s'ouvre en session temporaire."""
        try:
            chk = self.data.check_file(p)
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Import impossible"), exc)
            return
        if chk["contenu"].get("genre") != "deck":
            self.open_any(p)
            return
        if not self._prepare_pack(chk, p):
            return
        try:
            folder = self.data.import_deck_file(p)
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Import impossible"), exc)
            return
        nom = self.data.deck_name_of(folder.name) if hasattr(self.data, "deck_name_of") else folder.name
        r = QMessageBox.question(self, tr("Deck importé"), tr("Le deck « {n} » est maintenant dans vos projets.\nL'ouvrir maintenant ?", n=nom),
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r == QMessageBox.Yes and self._leave_session():
            self.data.open_project(folder.name)
            self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
        self.refresh_gallery()
        self._flash(tr("Deck « {n} » importé dans les projets", n=nom))
