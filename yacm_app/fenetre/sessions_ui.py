"""Sessions : récents, reprise, import."""
from __future__ import annotations

from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidgetItem, QMessageBox
from yacm_engine.i18n import tr


class SessionsUiMixin:
    """Sessions : récents, reprise, import."""

    # ------------------------------------------------------------------ récents
    def _fill_recents(self):
        self.recent_list.clear()
        for r in self.data.recents():
            it = QListWidgetItem(("📁 " if r["type"] == "projet" else "📄 ") + r["nom"])
            it.setData(Qt.UserRole, r)
            it.setToolTip(r["id"] if r["type"] == "fichier" else tr("Deck « {n} »", n=r["nom"]))
            self.recent_list.addItem(it)
        has = self.recent_list.count() > 0
        self.recent_title.setVisible(has)
        self.recent_list.setVisible(has)
        self.b_clear_recents.setVisible(has)

    def _fill_recent_menu(self):
        """Sous-menu Fichier › Récents : jamais vide (un sous-menu sans action n'est pas cliquable)."""
        self.recent_menu.clear()
        rec = self.data.recents()
        for r in rec:
            a = self.recent_menu.addAction(("📁 " if r["type"] == "projet" else "📄 ") + r["nom"])
            a.setToolTip(r["id"])
            a.triggered.connect(lambda _=False, r=r: self._open_recent(r))
        if rec:
            self.recent_menu.addSeparator()
            self.recent_menu.addAction(tr("Vider la liste")).triggered.connect(self._clear_recents)
        else:
            self.recent_menu.addAction(tr("(aucun récent)")).setEnabled(False)

    def _recent_chosen(self, item):
        self._open_recent(item.data(Qt.UserRole))

    def _open_recent(self, r: dict):
        if not self.maybe_save():
            return
        if r["type"] == "projet":
            if not self._leave_session():
                return
            self.data.open_project(r["id"])
            self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
            self.refresh_gallery()
        else:
            self.open_any(Path(r["id"]))

    def _clear_recents(self):
        self.data.clear_recents()
        self._fill_recents()
        self._flash(tr("Liste des récents vidée (aucun deck ni fichier supprimé)"))

    # ------------------------------------------------------------------ sessions temporaires
    def _leave_session(self) -> bool:
        """Avant de quitter un fichier / deck ouvert en session : s'il a été modifié, importer ou abandonner. False = annulé."""
        s = self.data.session
        if s is None:
            return True
        if s["kind"] == "deck" and self.data.session_modified():
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Question)
            box.setWindowTitle(tr("Deck ouvert depuis un fichier"))
            box.setText(tr("Ce deck est une session temporaire et il a été modifié.\nL'enregistrer dans vos projets, ou l'abandonner ?"))
            b_imp = box.addButton(tr("Importer dans mes projets"), QMessageBox.AcceptRole)
            b_ab = box.addButton(tr("Abandonner"), QMessageBox.DestructiveRole)
            box.addButton(tr("Annuler"), QMessageBox.RejectRole)
            box.exec()
            c = box.clickedButton()
            if c is b_imp:
                self._import_session()
                return True
            if c is not b_ab:
                return False
        self.data.end_session()
        self.refresh_gallery()
        return True

    def _import_session(self) -> Path:
        old = Path(self.path) if self.path else None
        dest = self.data.promote_session()
        if old is not None and old.parent != dest:
            self.path = dest / old.name
        self.refresh_gallery()
        self._flash(tr("Deck importé dans vos projets : « {n} »", n=self.data.deck().get("nom", dest.name)))
        return dest

    def _ask_session_save(self) -> bool:
        """Premier enregistrement d'une session : rester temporaire ou importer. False = annulé."""
        s = self.data.session
        if not s or s["kind"] != "deck" or s["asked"]:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle(tr("Enregistrer dans un deck temporaire"))
        if s.get("nouveau"):
            box.setText(tr("Ce deck n'est pas encore dans vos projets (session temporaire).\n"
                           "Voulez-vous l'enregistrer dans vos projets, ou rester en session temporaire ?"))
        else:
            box.setText(tr("Ce deck vient d'un fichier ou d'un exemple : il est temporaire.\n"
                           "Voulez-vous l'importer définitivement dans vos projets, ou rester en session temporaire ?"))
        b_imp = box.addButton(tr("Importer dans mes projets"), QMessageBox.AcceptRole)
        b_tmp = box.addButton(tr("Rester en session temporaire"), QMessageBox.AcceptRole)
        box.addButton(tr("Annuler"), QMessageBox.RejectRole)
        box.exec()
        c = box.clickedButton()
        if c is b_imp:
            self._import_session()
            return True
        if c is b_tmp:
            s["asked"] = True
            return True
        return False
