"""Gestionnaire de projets, et avertissement avant d'ouvrir un pack qui contient du code."""
from __future__ import annotations

import hashlib
import logging
import time

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QVBoxLayout
from pathlib import Path

from yacm_engine.i18n import tr
from ..couleurs_ui import AVERTISSEMENT

from .apercus import _checker
from .fichier_pack import CorbeilleDialog, SaveOptionsDialog
from ..erreurs import afficher_erreur

_log = logging.getLogger("yacm")


class ProjectsDialog(QDialog):
    """Bibliothèque des decks de USERDATA/PROJETS : vignette, nom, nombre de cartes, date, pack.
    Ouvrir / Nouveau / Importer sont renvoyés à l'appelant dans `action` (il gère les sessions et l'enregistrement) ;
    Renommer / Dupliquer / Exporter / Supprimer / Ouvrir le dossier sont faits ici."""

    THUMB_W = 150

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.action: tuple | None = None            # ("open", slug) | ("new", None) | ("import", chemin)
        self.setWindowTitle(tr("Bibliothèque de projets"))
        self.resize(960, 620)
        self._queue: list[tuple[QListWidgetItem, dict]] = []
        self._cache_dir = data.user / ".cache" / "projthumbs"
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        self._checker = _checker(64, 8)

        lay = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.search = QLineEdit(placeholderText=tr("Rechercher un deck…"))
        self.search.textChanged.connect(self._filter)
        bar.addWidget(self.search, 1)
        bar.addWidget(QLabel(tr("Trier par")))
        self.sort = QComboBox()
        for label, key in ((tr("Modifié récemment"), "date"), (tr("Nom"), "nom"), (tr("Nombre de cartes"), "cartes")):
            self.sort.addItem(label, key)
        self.sort.currentIndexChanged.connect(lambda _=0: self.populate())
        bar.addWidget(self.sort)
        b_new = QPushButton(tr("＋ Nouveau deck…"))
        b_new.clicked.connect(lambda: self._finish(("new", None)))
        b_imp = QPushButton(tr("Importer un fichier…"))
        b_imp.setToolTip(tr("Ouvre un .yacmdeck ou .yacmcard (session temporaire : rien n'est importé tant que vous n'enregistrez pas)"))
        b_imp.clicked.connect(self._import)
        bar.addWidget(b_new)
        bar.addWidget(b_imp)
        lay.addLayout(bar)

        self.grid = QListWidget()
        self.grid.setViewMode(QListWidget.IconMode)
        self.grid.setResizeMode(QListWidget.Adjust)
        self.grid.setMovement(QListWidget.Static)
        self.grid.setWordWrap(True)
        self.grid.setUniformItemSizes(True)
        self.grid.setSpacing(8)
        self.grid.setIconSize(QSize(self.THUMB_W, int(self.THUMB_W * 1.5)))
        self.grid.setGridSize(QSize(self.THUMB_W + 40, int(self.THUMB_W * 1.5) + 70))
        self.grid.setSelectionMode(QAbstractItemView.SingleSelection)
        self.grid.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self._menu)
        self.grid.itemDoubleClicked.connect(lambda it: self._open(it))
        self.grid.itemSelectionChanged.connect(self._sel_changed)
        lay.addWidget(self.grid, 1)

        self.info = QLabel("")
        self.info.setObjectName("muted")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)

        row = QHBoxLayout()
        self.b_ren = QPushButton(tr("Renommer…"))
        self.b_dup = QPushButton(tr("Dupliquer"))
        self.b_exp = QPushButton(tr("Exporter .yacmdeck…"))
        self.b_dir = QPushButton(tr("Ouvrir le dossier"))
        self.b_del = QPushButton(tr("Supprimer…"))
        for b, f in ((self.b_ren, self._rename), (self.b_dup, self._duplicate), (self.b_exp, self._export),
                     (self.b_dir, self._folder), (self.b_del, self._delete)):
            b.clicked.connect(lambda _=False, f=f: f())
            row.addWidget(b)
        self.b_trash = QPushButton(tr("Corbeille…"))
        self.b_trash.setToolTip(tr("Decks supprimés, restaurables pendant {j} jours", j=self.data.config().get("corbeille_jours", self.data.CORBEILLE_JOURS)))
        self.b_trash.clicked.connect(self._corbeille)
        row.addWidget(self.b_trash)
        row.addStretch(1)
        self.b_open = QPushButton(tr("Ouvrir"))
        self.b_open.setDefault(True)
        self.b_open.clicked.connect(lambda: self._open(self.grid.currentItem()))
        b_close = QPushButton(tr("Fermer"))
        b_close.clicked.connect(self.reject)
        row.addWidget(self.b_open)
        row.addWidget(b_close)
        lay.addLayout(row)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._thumb_step)
        self.populate()

    # ------------------------------------------------------------------ liste
    def populate(self, select: str | None = None):
        keep = select or self._cur_slug()
        infos = self.data.project_infos()
        key = self.sort.currentData()
        infos.sort(key=(lambda d: -d["date"]) if key == "date" else (lambda d: d["nom"].lower()) if key == "nom" else (lambda d: -d["cartes"]))
        self.grid.clear()
        self._queue.clear()
        for d in infos:
            date = time.strftime("%d/%m/%Y", time.localtime(d["date"]))
            n = d["cartes"]
            txt = f"{'● ' if d['courant'] else ''}{d['nom']}\n" + tr("{n} carte(s) · {d}", n=n, d=date)
            it = QListWidgetItem(txt)
            it.setData(Qt.UserRole, d["slug"])
            it.setData(Qt.UserRole + 1, d)
            it.setIcon(QIcon(self._placeholder(d)))
            ver = f" v{d['version']}" if d["version"] else ""
            it.setToolTip(tr("{n}\nPack : {p}{v}\nDossier : {s}", n=d["nom"], p=d["pack"] or "?", v=ver, s=d["slug"]))
            if not d["compatible"]:
                it.setForeground(QColor("#8a8070"))
            self.grid.addItem(it)
            if d["compatible"] and d["premiere"] is not None:
                self._queue.append((it, d))
            if d["slug"] == keep:
                self.grid.setCurrentItem(it)
        if self.grid.currentItem() is None and self.grid.count():
            self.grid.setCurrentRow(0)
        self._filter(self.search.text())
        self._sel_changed()
        self._load_cached()
        self.timer.start(15)

    def _placeholder(self, d) -> QPixmap:
        pm = QPixmap(self.THUMB_W, int(self.THUMB_W * 1.5))
        pm.fill(QColor("#1b1814"))
        p = QPainter(pm)
        p.setPen(QColor("#5a5144"))
        p.drawText(pm.rect(), Qt.AlignCenter, tr("(vide)") if not d["cartes"] else "…" if d["compatible"] else d["pack"] or "?")
        p.end()
        return pm

    def _thumb_path(self, d) -> Path:
        c = d["premiere"]
        key = hashlib.sha1(f"{d['slug']}|{c.stat().st_mtime_ns}|{self.data.pack.id}|{self.data.pack.manifest.get('version','')}".encode()).hexdigest()[:16]
        return self._cache_dir / f"{key}.png"

    def _load_cached(self):
        rest = []
        for it, d in self._queue:
            f = self._thumb_path(d)
            if f.exists():
                it.setIcon(QIcon(QPixmap(str(f))))
            else:
                rest.append((it, d))
        self._queue = rest

    def _thumb_step(self):
        if not self._queue:
            self.timer.stop()
            return
        it, d = self._queue.pop(0)
        try:
            from yacm_engine import render_card
            card = self.data.load_card(d["premiere"])
            img = render_card(card, self.data.pack, scale=0.25)
            img = img.scaledToWidth(self.THUMB_W * 2, Qt.SmoothTransformation)
            f = self._thumb_path(d)
            img.save(str(f), "PNG")
            it.setIcon(QIcon(QPixmap.fromImage(img)))
        except Exception:
            _log.exception("exception rattrapée")

    def _filter(self, text):
        t = (text or "").lower().strip()
        for i in range(self.grid.count()):
            it = self.grid.item(i)
            it.setHidden(bool(t) and t not in it.data(Qt.UserRole + 1)["nom"].lower())

    # ------------------------------------------------------------------ sélection / actions
    def _cur(self):
        it = self.grid.currentItem()
        return it.data(Qt.UserRole + 1) if it is not None and not it.isHidden() else None

    def _cur_slug(self):
        d = self._cur()
        return d["slug"] if d else None

    def _sel_changed(self):
        d = self._cur()
        for b in (self.b_ren, self.b_dup, self.b_dir, self.b_del, self.b_open, self.b_exp):
            b.setEnabled(d is not None)
        if d is None:
            self.info.setText(tr("Aucun deck. « Nouveau deck… » en crée un ; il n'apparaît ici qu'une fois enregistré."))
            return
        self.b_open.setEnabled(d["compatible"])
        self.b_exp.setEnabled(d["compatible"])
        self.b_del.setEnabled(not d["courant"])
        date = time.strftime("%d/%m/%Y %H:%M", time.localtime(d["date"]))
        ver = f" v{d['version']}" if d["version"] else ""
        txt = tr("{n} — {c} carte(s) — modifié le {d} — pack {p}{v}", n=d["nom"], c=d["cartes"], d=date, p=d["pack"] or "?", v=ver)
        if not d["compatible"]:
            txt += "\n" + tr("Ce deck est d'un autre pack que le pack actif : changez de pack pour l'ouvrir.")
        elif d["courant"]:
            txt += "\n" + tr("Deck actuellement ouvert (fermez-le pour le supprimer).")
        self.info.setText(txt)

    def _finish(self, action):
        self.action = action
        self.accept()

    def _open(self, it):
        d = it.data(Qt.UserRole + 1) if it is not None else None
        if d and d["compatible"]:
            self._finish(("open", d["slug"]))

    def _import(self):
        f, _ = QFileDialog.getOpenFileName(self, tr("Ouvrir une carte ou un deck depuis un fichier"), str(self.data.user / "EXPORTS"),
                                           tr("Carte ou deck") + " (*.yacmcard *.yacmdeck)")
        if f:
            self._finish(("import", f))

    def _rename(self):
        d = self._cur()
        if not d:
            return
        n, ok = QInputDialog.getText(self, tr("Renommer le deck"), tr("Nom du deck :"), text=d["nom"])
        if ok and n.strip():
            self.data.rename_project_slug(d["slug"], n.strip())
            self.populate(d["slug"])

    def _duplicate(self):
        d = self._cur()
        if not d:
            return
        try:
            new = self.data.duplicate_project(d["slug"])
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Duplication impossible"), exc)
            return
        self.populate(new)

    def _export(self):
        d = self._cur()
        if not d or not d["compatible"]:
            return
        opt = SaveOptionsDialog(self.data, tr("Exporter le deck « {n} »", n=d["nom"]), self)
        if not opt.exec():
            return
        mode = opt.choice()
        f, _ = QFileDialog.getSaveFileName(self, tr("Exporter le deck"), str(self.data.user / "EXPORTS" / f"{d['slug']}.yacmdeck"), "Deck (*.yacmdeck)")
        if not f:
            return
        if not f.lower().endswith(".yacmdeck"):
            f += ".yacmdeck"
        try:
            n = self.data.export_deck_file(f, mode, slug=d["slug"])
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Export impossible"), exc)
            return
        self.info.setText(tr("{n} carte(s) exportée(s) dans {f}", n=n, f=f))

    def _folder(self):
        d = self._cur()
        if d:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(d["dir"])))

    def _corbeille(self):
        dlg = CorbeilleDialog(self.data, self)
        dlg.exec()
        self.populate(select=dlg.restaure)

    def _delete(self):
        d = self._cur()
        if not d or d["courant"]:
            return
        r = QMessageBox.question(self, tr("Supprimer le deck"),
                                 tr("Mettre « {n} » et ses {c} carte(s) à la corbeille ?\nVous pourrez le restaurer depuis « Corbeille… » pendant {j} jours.",
                                    n=d["nom"], c=d["cartes"], j=self.data.config().get("corbeille_jours", self.data.CORBEILLE_JOURS)),
                                 QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        if r != QMessageBox.Yes:
            return
        try:
            self.data.delete_project(d["slug"])
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Suppression impossible"), exc)
            return
        self.populate()

    def _menu(self, pos):
        it = self.grid.itemAt(pos)
        if it is None:
            return
        self.grid.setCurrentItem(it)
        d = self._cur()
        m = QMenu(self)
        acts = [(m.addAction(tr("Ouvrir")), lambda: self._open(it), d["compatible"]),
                (m.addAction(tr("Renommer…")), self._rename, True),
                (m.addAction(tr("Dupliquer")), self._duplicate, True),
                (m.addAction(tr("Exporter .yacmdeck…")), self._export, d["compatible"]),
                (m.addAction(tr("Ouvrir le dossier")), self._folder, True),
                (m.addAction(tr("Supprimer…")), self._delete, not d["courant"])]
        for a, f, en in acts:
            a.setEnabled(en)
        r = m.exec(self.grid.mapToGlobal(pos))
        for a, f, _ in acts:
            if a is r:
                f()


# --- avertissement : code Python d'un pack externe
class CodeWarningDialog(QDialog):
    """Avant d'exécuter les scripts Python d'un pack qui ne vient pas de l'application.
    Résultat dans `choice` : « autoriser » | « sans_code » | « annuler » ; `all_packs` : « j'accepte les risques » pour tous les packs."""

    def __init__(self, info: dict, nom: str, version: str, origine: str, cancelable: bool = True, parent=None):
        super().__init__(parent)
        self.choice, self.all_packs = "annuler", False
        self.setWindowTitle(tr("Pack externe contenant du code Python"))
        self.setMinimumWidth(620)
        lay = QVBoxLayout(self)
        head = QLabel("⚠  " + tr("Le pack « {p} » (version {v}) contient {n} script(s) Python.", p=nom, v=version or "?", n=len(info["scripts"])))
        head.setWordWrap(True)
        head.setStyleSheet("font-weight: bold; font-size: 14px;")
        lay.addWidget(head)
        body = QLabel(tr(
            "Origine : {o}\n\nCes scripts s'exécuteraient avec les mêmes droits que YACM : ils peuvent lire, modifier ou supprimer vos fichiers, "
            "et accéder au réseau. YACM ne les isole pas (il n'y a pas de bac à sable).\n\n"
            "N'autorisez que si vous faites confiance à l'auteur. « Ouvrir sans exécuter le code » affiche le pack, mais les éléments "
            "qui dépendent de ces scripts seront absents.", o=origine))
        body.setWordWrap(True)
        lay.addWidget(body)
        if info.get("change"):
            ch = QLabel(tr("Les scripts de ce pack ont CHANGÉ depuis la dernière autorisation : vérifiez-les avant de continuer."))
            ch.setWordWrap(True)
            ch.setStyleSheet(f"color: {AVERTISSEMENT}; font-weight: bold;")
            lay.addWidget(ch)
        lst = QListWidget()
        lst.setMaximumHeight(130)
        for f in info["scripts"][:40]:
            lst.addItem(f)
        if len(info["scripts"]) > 40:
            lst.addItem(tr("… et {n} autre(s)", n=len(info["scripts"]) - 40))
        lay.addWidget(lst)
        self.chk = QCheckBox(tr("Je comprends les risques : ne plus afficher cet avertissement pour les packs externes"))
        self.chk.setToolTip(tr("Tous les packs externes pourront alors exécuter leurs scripts sans demander. Réversible : "
                               "Fichier › Réinitialiser les autorisations de code."))
        lay.addWidget(self.chk)
        row = QHBoxLayout()
        row.addStretch(1)
        b_safe = QPushButton(tr("Ouvrir sans exécuter le code"))
        b_safe.setDefault(True)
        self.b_ok = QPushButton(tr("Autoriser ce pack"))
        b_cancel = QPushButton(tr("Annuler"))
        b_safe.clicked.connect(lambda: self._done("sans_code"))
        self.b_ok.clicked.connect(self._allow)
        b_cancel.clicked.connect(self.reject)
        self.chk.toggled.connect(lambda on: self.b_ok.setText(tr("J'accepte les risques et j'autorise") if on else tr("Autoriser ce pack")))
        for b in (b_safe, self.b_ok) + ((b_cancel,) if cancelable else ()):
            row.addWidget(b)
        lay.addLayout(row)
        self._cancelable = cancelable

    def _done(self, choice: str):
        self.choice = choice
        self.accept()

    def _allow(self):
        if self.chk.isChecked():
            r = QMessageBox.warning(
                self, tr("Confirmer l'acceptation des risques"),
                tr("Vous allez désactiver l'avertissement pour TOUS les packs externes : leurs scripts s'exécuteront sans autre question, "
                   "y compris ceux de fichiers reçus d'inconnus.\n\nConfirmer ?"),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                return
            self.all_packs = True
        self._done("autoriser")

    def reject(self):
        if self._cancelable:
            self.choice = "annuler"
        else:
            self.choice = "sans_code"          # fermer la fenêtre = ne pas exécuter
        super().reject()
