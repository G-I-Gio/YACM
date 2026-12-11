"""Fenêtres des extensions : activation d'une extension, gestion (interrupteur général, liste, autorisations)."""
from __future__ import annotations

import logging

from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QSplitter,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from yacm_engine.extensions import AUTORISEE, A_AUTORISER, DESACTIVEE, EXEMPTEE, INTERRUPTEUR, INVALIDE, MODIFIEE
from yacm_engine.i18n import tr
from .couleurs_ui import AVERTISSEMENT

_log = logging.getLogger("yacm")


def etat_libelle(etat: str) -> str:
    return {INVALIDE: tr("Invalide"), INTERRUPTEUR: tr("Désactivée (interrupteur général)"), DESACTIVEE: tr("Désactivée (case décochée)"), A_AUTORISER: tr("À autoriser"),
            MODIFIEE: tr("Modifiée : à réautoriser"), AUTORISEE: tr("Autorisée"), EXEMPTEE: tr("Autorisée (livrée avec le pack)")}.get(etat, etat)


def origine_libelle(ext) -> str:
    return tr("Pack {p}", p=ext.pack_id) if ext.origine == "pack" else tr("Globale")


class ActivationDialog(QDialog):
    """Avant d'autoriser une extension : ce qu'elle contient (fichiers, bibliothèques embarquées, binaires) et le risque."""

    def __init__(self, ext, info: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Autoriser une extension"))
        self.setMinimumWidth(640)
        lay = QVBoxLayout(self)
        head = QLabel("⚠  " + tr("Autoriser l'extension « {n} » (version {v}) ?", n=ext.nom, v=ext.version or "?"))
        head.setWordWrap(True)
        head.setStyleSheet("font-weight: bold; font-size: 14px;")
        lay.addWidget(head)
        body = QLabel(tr(
            "Origine : {o}\nAuteur : {a}\n\n{d}\n\nUne extension s'exécute avec les mêmes droits que YACM : elle peut lire, modifier ou supprimer "
            "vos fichiers, accéder au réseau et agir sur l'application. YACM ne l'isole pas (il n'y a pas de bac à sable). "
            "N'autorisez que si vous faites confiance à son auteur.", o=origine_libelle(ext), a=ext.auteur or "?", d=ext.description))
        body.setWordWrap(True)
        lay.addWidget(body)
        if info.get("change"):
            ch = QLabel(tr("Les fichiers de cette extension ont CHANGÉ depuis la dernière autorisation : vérifiez-les avant de continuer."))
            ch.setWordWrap(True)
            ch.setStyleSheet(f"color: {AVERTISSEMENT}; font-weight: bold;")
            lay.addWidget(ch)
        libs = [f for f in info["scripts"] if f.startswith("lib/")]
        if libs:
            lb = QLabel(tr("Cette extension embarque ses propres bibliothèques ({n} fichier(s) dans lib/).", n=len(libs)))
            lb.setWordWrap(True)
            lay.addWidget(lb)
        if info["binaires"]:
            bn = QLabel("⚠  " + tr("Elle contient {n} fichier(s) binaire(s) (code compilé, non lisible) :", n=len(info["binaires"])))
            bn.setStyleSheet(f"color: {AVERTISSEMENT}; font-weight: bold;")
            lay.addWidget(bn)
        lst = QListWidget()
        lst.setMaximumHeight(150)
        for f in info["scripts"][:60]:
            lst.addItem(("⚠ " if f in info["binaires"] else "") + f)
        if len(info["scripts"]) > 60:
            lst.addItem(tr("… et {n} autre(s)", n=len(info["scripts"]) - 60))
        lay.addWidget(lst)
        lay.addWidget(QLabel(tr("Empreinte (SHA-256) : {h}", h=info["hash"][:16] + "…")))
        row = QHBoxLayout()
        row.addStretch(1)
        b_cancel = QPushButton(tr("Annuler"))
        b_cancel.setDefault(True)
        self.b_ok = QPushButton(tr("Autoriser cette extension"))
        b_cancel.clicked.connect(self.reject)
        self.b_ok.clicked.connect(self.accept)
        row.addWidget(b_cancel)
        row.addWidget(self.b_ok)
        lay.addLayout(row)


class ExtensionsDialog(QDialog):
    """Interrupteur général, liste des extensions (pack actif et globales), autorisation / retrait, détails."""

    def __init__(self, win, parent=None):
        super().__init__(parent or win)
        self.win = win
        self.data = win.data
        self.setWindowTitle(tr("Extensions"))
        self.resize(820, 520)
        lay = QVBoxLayout(self)
        self.chk = QCheckBox(tr("Autoriser les extensions"))
        self.chk.setToolTip(tr("Désactivé par défaut. Tant que cette case n'est pas cochée, aucune extension n'est chargée."))
        self.chk.setChecked(self.data.extensions.actif)
        self.chk.clicked.connect(self._toggle)
        lay.addWidget(self.chk)
        self.note = QLabel()
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        split = QSplitter(Qt.Horizontal)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels([tr("Extension"), tr("Version"), tr("Origine"), tr("État")])
        self.tree.setRootIsDecorated(False)
        self.tree.itemSelectionChanged.connect(self._details)
        self.tree.itemChanged.connect(self._case)
        split.addWidget(self.tree)
        self.det = QLabel()
        self.det.setWordWrap(True)
        self.det.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.det.setTextInteractionFlags(Qt.TextSelectableByMouse)
        wd = QWidget()
        QVBoxLayout(wd).addWidget(self.det)
        split.addWidget(wd)
        split.setSizes([480, 340])
        lay.addWidget(split, 1)
        row = QHBoxLayout()
        self.b_auth = QPushButton(tr("Autoriser…"))
        self.b_revoke = QPushButton(tr("Retirer l'autorisation"))
        self.b_dir = QPushButton(tr("Ouvrir le dossier"))
        self.b_log = QPushButton(tr("Ouvrir le journal"))
        b_close = QPushButton(tr("Fermer"))
        self.b_auth.clicked.connect(self._authorize)
        self.b_revoke.clicked.connect(self._revoke)
        self.b_dir.clicked.connect(self._open_dir)
        self.b_log.clicked.connect(self._open_log)
        b_close.clicked.connect(self.accept)
        for b in (self.b_auth, self.b_revoke, self.b_dir, self.b_log):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(b_close)
        lay.addLayout(row)
        self.refresh()

    # ------------------------------------------------------------------
    def current(self):
        it = self.tree.currentItem()
        return self.data.extensions.get(it.data(0, Qt.UserRole)) if it else None

    def refresh(self, keep: str | None = None):
        g = self.data.extensions
        keep = keep or (self.tree.currentItem().data(0, Qt.UserRole) if self.tree.currentItem() else None)
        self.chk.setChecked(g.actif)
        self.tree.blockSignals(True)
        self.tree.clear()
        for ext in g.liste():
            it = QTreeWidgetItem([ext.nom, ext.version, origine_libelle(ext), etat_libelle(g.etat(ext))])
            it.setData(0, Qt.UserRole, ext.uid)
            it.setFlags((it.flags() | Qt.ItemIsUserCheckable) if not ext.erreurs and g.actif else (it.flags() & ~Qt.ItemIsUserCheckable))
            it.setCheckState(0, Qt.Checked if g.activee(ext) else Qt.Unchecked)
            it.setToolTip(0, tr("Coche = extension activée (elle devra encore être autorisée si elle ne l'est pas déjà)."))
            self.tree.addTopLevelItem(it)
            if ext.uid == keep:
                self.tree.setCurrentItem(it)
        self.tree.blockSignals(False)
        self.note.setText(tr("Aucune extension n'est installée. Les extensions d'un pack vont dans son dossier « extensions », les extensions "
                             "globales dans USERDATA/EXTENSIONS.") if not self.tree.topLevelItemCount() else (
            "" if g.actif else tr("Les extensions sont désactivées : aucune ne peut s'exécuter.")))
        if self.tree.currentItem() is None and self.tree.topLevelItemCount():
            self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self._details()

    def _details(self):
        ext, g = self.current(), self.data.extensions
        self.b_auth.setEnabled(False)
        self.b_revoke.setEnabled(False)
        self.b_dir.setEnabled(ext is not None)
        jf = g.journal_path(ext) if ext is not None else None
        self.b_log.setEnabled(bool(jf and jf.exists()))
        if ext is None:
            self.det.setText("")
            return
        etat = g.etat(ext)
        info = g.info(ext)
        lines = [f"<b>{ext.nom}</b> {ext.version}", tr("Origine : {o}", o=origine_libelle(ext)), tr("État : {e}", e=etat_libelle(etat))]
        if ext.auteur:
            lines.append(tr("Auteur : {a}", a=ext.auteur))
        if ext.description:
            lines.append(ext.description)
        if ext.erreurs:
            lines.append("<span style='color:" + AVERTISSEMENT + "'>" + "<br>".join(ext.erreurs) + "</span>")
        else:
            lines.append(tr("{n} fichier(s), dont {b} binaire(s) ; empreinte {h}", n=len(info["scripts"]), b=len(info["binaires"]), h=info["hash"][:12]))
            if g.erreurs_consecutives(ext.uid):
                lines.append("<span style='color:" + AVERTISSEMENT + "'>" + tr("{k} erreur(s) de suite pendant cette session.", k=g.erreurs_consecutives(ext.uid)) + "</span>")
            if [f for f in info["scripts"] if f.startswith("lib/")]:
                lines.append(tr("Embarque ses propres bibliothèques (lib/)."))
            if ext.actions:
                lines.append(tr("Actions : {a}", a=", ".join(a["libelle"] for a in ext.actions)))
        self.det.setText("<br>".join(lines))
        self.b_auth.setEnabled(not ext.erreurs and etat in (A_AUTORISER, MODIFIEE, INTERRUPTEUR) and g.actif)
        self.b_revoke.setEnabled(not ext.erreurs and bool(info["approuve"] or info["change"]))
        self.b_auth.setEnabled(self.b_auth.isEnabled() and etat != DESACTIVEE)

    # ------------------------------------------------------------------
    def _toggle(self, on: bool):
        g = self.data.extensions
        if on:
            r = QMessageBox.warning(self, tr("Autoriser les extensions"), tr(
                "Les extensions sont des programmes Python : une fois autorisées, elles s'exécutent avec les mêmes droits que YACM "
                "(fichiers, réseau…) et ne sont pas isolées.\n\nCette case ne charge rien à elle seule : chaque extension doit encore être "
                "autorisée une par une, sauf celles livrées avec un pack de confiance.\n\nActiver les extensions ?"),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                self.chk.setChecked(False)
                return
        g.set_actif(bool(on))
        self.refresh()
        self.win.refresh_extensions_menu()

    def _case(self, it, col):
        """Case à cocher d'une extension : cocher l'active (avec la demande d'autorisation si elle est nécessaire), décocher la désactive."""
        if col != 0:
            return
        ext = self.data.extensions.get(it.data(0, Qt.UserRole))
        if ext is None:
            return
        on = it.checkState(0) == Qt.Checked
        if on:
            self.win._enable_extension(ext)
        else:
            self.data.extensions.set_activee(ext, False)
        self.win.refresh_extensions_menu()
        QTimer.singleShot(0, lambda uid=ext.uid: self.refresh(uid))       # la liste est reconstruite hors du signal de l'élément modifié

    def _authorize(self):
        ext = self.current()
        if ext is not None and self.win._enable_extension(ext):
            self.refresh(ext.uid)
            self.win.refresh_extensions_menu()

    def _revoke(self):
        ext = self.current()
        if ext is None:
            return
        self.data.extensions.retirer(ext)
        self.refresh(ext.uid)
        self.win.refresh_extensions_menu()

    def _open_log(self):
        ext = self.current()
        jf = self.data.extensions.journal_path(ext) if ext is not None else None
        if jf is not None and jf.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(jf)))

    def _open_dir(self):
        ext = self.current()
        if ext is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(ext.dir)))
