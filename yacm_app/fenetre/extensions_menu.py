"""Menu des extensions."""
from __future__ import annotations

import contextlib
from pathlib import Path
from types import SimpleNamespace
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox, QDialog
from yacm_engine.i18n import tr
from ..extensions_ui import ActivationDialog, ExtensionsDialog, etat_libelle
from yacm_engine.extensions import AUTORISEE, A_AUTORISER, DESACTIVEE, EXEMPTEE, INVALIDE, MODIFIEE


class ExtensionsMenuMixin:
    """Menu des extensions."""

    # ================================================================== extensions
    def refresh_extensions_menu(self):
        """Menu « Extensions » : une entrée par extension (pack actif et globales), ses actions en sous-menu."""
        m = self.ext_menu
        m.clear()
        g = self.data.extensions
        if not g.actif:
            a = m.addAction(tr("Les extensions sont désactivées"))
            a.setEnabled(False)
        else:
            exts = g.liste()
            if not exts:
                a = m.addAction(tr("Aucune extension installée"))
                a.setEnabled(False)
            for ext in exts:
                etat = g.etat(ext)
                sub = m.addMenu(ext.nom + ("" if etat in (AUTORISEE, EXEMPTEE) else "  (" + etat_libelle(etat).lower() + ")"))
                if etat == INVALIDE:
                    a = sub.addAction(tr("Extension invalide : voir « Gérer les extensions… »"))
                    a.setEnabled(False)
                elif etat == DESACTIVEE:
                    sub.addAction(tr("Activer…")).triggered.connect(lambda _=False, e=ext: self._enable_extension(e))
                elif etat in (A_AUTORISER, MODIFIEE):
                    sub.addAction(tr("Autoriser…")).triggered.connect(lambda _=False, e=ext: self._activate_extension(e))
                else:
                    for act_ in ext.actions:
                        a = sub.addAction(act_["libelle"])
                        a.setEnabled(not (act_.get("portee") == "deck" and self.data.project is None))
                        a.triggered.connect(lambda _=False, u=ext.uid, i=act_["id"]: self.action_extension(u, i))
        m.addSeparator()
        m.addAction(tr("Gérer les extensions…")).triggered.connect(self.action_manage_extensions)

    def action_manage_extensions(self):
        ExtensionsDialog(self).exec()
        self.refresh_extensions_menu()

    def _enable_extension(self, ext) -> bool:
        """Coche l'extension ; si elle n'est pas encore autorisée, l'avertissement d'autorisation s'affiche. Refus = elle reste décochée."""
        g = self.data.extensions
        if not g.actif or ext.erreurs:
            return self._activate_extension(ext)
        g.set_activee(ext, True)
        if g.etat(ext) in (A_AUTORISER, MODIFIEE) and not self._activate_extension(ext):
            g.set_activee(ext, False)
            return False
        self.refresh_extensions_menu()
        return True

    def _activate_extension(self, ext) -> bool:
        """Fenêtre d'avertissement puis autorisation (empreinte de tous les fichiers). False = refusée / annulée."""
        g = self.data.extensions
        if not g.actif:
            self._flash(tr("Activez d'abord les extensions : Extensions › Gérer les extensions…"), warn=True)
            return False
        if ext.erreurs:
            QMessageBox.warning(self, tr("Extension invalide"), "\n".join(ext.erreurs))
            return False
        if ActivationDialog(ext, g.info(ext), self).exec() != QDialog.Accepted:
            return False
        g.autoriser(ext)
        self._flash(tr("Extension « {n} » autorisée", n=ext.nom))
        self.refresh_extensions_menu()
        return True

    def action_extension(self, uid: str, action_id: str):
        """Exécute une action d'extension (accès libre à l'application). Une erreur de l'extension ne fait jamais tomber YACM :
        message, journal dédié, proposition de la désactiver après des erreurs répétées. Une action qui touche aux cartes est
        journalisée : elle s'annule depuis l'onglet Historique, même si elle a planté en chemin."""
        g = self.data.extensions
        ext = g.get(uid)
        if ext is None:
            return
        if g.etat(ext) in (A_AUTORISER, MODIFIEE):
            g.decharger(uid)                                  # un code modifié ne reste jamais en mémoire en attendant la décision
            if not self._activate_extension(ext):
                return
        if not g.peut_executer(ext):
            g.decharger(uid)
            self._flash(tr("Extension désactivée : cochez-la dans Extensions › Gérer les extensions…") if g.etat(ext) == DESACTIVEE
                        else tr("Extension non autorisée"), warn=True)
            return
        action = next((a for a in ext.actions if a["id"] == action_id), {})
        portee = action.get("portee", "aucune")
        if portee != "aucune" and self.dirty and not self.maybe_save():       # l'extension travaille sur ce qui est enregistré
            return
        ctx = SimpleNamespace(fenetre=self, ws=self.data, pack=self.data.pack, projet=self.data.project, dossier=ext.dir, extension=ext)
        label = tr("Extension : {n} — {a}", n=ext.nom, a=action.get("libelle", action_id))
        if portee == "aucune":
            journal = contextlib.nullcontext()
        else:
            only = [Path(self.path)] if portee == "carte" and self.path is not None and Path(self.path).exists() else None
            journal = self.data.journaled(label, only, kind="extension", min_cards=1) if (portee != "carte" or only) else contextlib.nullcontext()
        with journal:
            res = g.appeler_protege(ext, action_id, ctx)
        self._thumbs.clear()
        self.refresh_gallery()
        self.refresh_history()
        if self.path is not None and Path(self.path).exists() and not self.dirty:
            self._load_into_ui(self.data.load_card(self.path), self.path)
        if not res.ok:
            self._extension_error(ext, res)

    def _extension_error(self, ext, res) -> None:
        """Message d'erreur d'une extension (court) avec accès à son journal ; propose de la désactiver après des erreurs répétées."""
        g = self.data.extensions
        box = QMessageBox(QMessageBox.Warning, tr("Extension"), tr("L'extension « {n} » a rencontré une erreur :\n{e}", n=ext.nom, e=res.erreur), QMessageBox.Close, self)
        if res.journal is not None:
            box.setInformativeText(tr("Le détail est dans son journal : {f}", f=str(res.journal)))
            b_log = box.addButton(tr("Ouvrir le journal"), QMessageBox.ActionRole)
        else:
            b_log = None
        box.exec()
        if b_log is not None and box.clickedButton() is b_log:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(res.journal)))
        if res.proposer_desactivation and not g.exemptee(ext):
            r = QMessageBox.question(self, tr("Extension"), tr(
                "L'extension « {n} » a échoué {k} fois de suite. La désactiver (vous pourrez la réautoriser dans « Gérer les extensions ») ?",
                n=ext.nom, k=res.consecutives), QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r == QMessageBox.Yes:
                g.retirer(ext)
                self.refresh_extensions_menu()
                self._flash(tr("Extension « {n} » désactivée", n=ext.nom))
            else:
                g.raz_erreurs(ext.uid)
