"""Bibliothèque d'images, de dégradés et de styles."""
from __future__ import annotations

import hashlib
import time

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QApplication, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QSlider, QSplitter, QVBoxLayout, QWidget
from pathlib import Path

from yacm_engine.i18n import tr
from ..confirmations import confirmer

from ..workspace import IMG_EXTS
from .apercus import _checker


class LibraryDialog(QDialog):
    """Explorateur visuel : sous-dossiers = catégories, miniatures, recherche, import, collage, glisser-déposer."""

    THUMB = 256

    def __init__(self, data, sub=None, title="", parent=None, multiple=False):
        super().__init__(parent)
        self.data, self.sub = data, sub or data.dossier_images()
        self.setWindowTitle(title)
        self.resize(980, 640)
        self.setAcceptDrops(True)
        self.selected: str | None = None
        self.selected_all: list[str] = []                 # avec `multiple` : toutes les images choisies (`selected` est la première)
        self._queue: list[QListWidgetItem] = []
        self._checker = _checker()
        self._cache_dir = data.user / ".cache" / "thumbs"
        self._cache_dir.mkdir(parents=True, exist_ok=True)

        lay = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.search = QLineEdit(placeholderText=tr("Rechercher…"))
        self.search.textChanged.connect(self._filter)
        bar.addWidget(self.search, 1)
        bar.addWidget(QLabel(tr("Taille")))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(64, 256)
        self.slider.setValue(140)
        self.slider.setFixedWidth(150)
        self.slider.valueChanged.connect(self._resize_thumbs)
        bar.addWidget(self.slider)
        b_imp = QPushButton(tr("Importer…"))
        b_imp.clicked.connect(self._import)
        b_paste = QPushButton(tr("Coller"))
        b_paste.setToolTip(tr("Coller l'image du presse-papiers dans la bibliothèque"))
        b_paste.clicked.connect(self._paste)
        bar.addWidget(b_imp)
        bar.addWidget(b_paste)
        lay.addLayout(bar)

        split = QSplitter()
        split.setChildrenCollapsible(False)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.folders = QListWidget()
        self.folders.currentRowChanged.connect(self._populate)
        ll.addWidget(self.folders, 1)
        b_new = QPushButton(tr("＋ Nouveau dossier"))
        b_new.clicked.connect(self._new_folder)
        ll.addWidget(b_new)
        left.setMaximumWidth(230)
        split.addWidget(left)
        self.grid = QListWidget()
        self.grid.setViewMode(QListWidget.IconMode)
        self.grid.setResizeMode(QListWidget.Adjust)
        self.grid.setMovement(QListWidget.Static)
        self.grid.setWordWrap(True)
        self.grid.setUniformItemSizes(True)
        self.grid.setContextMenuPolicy(Qt.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self._menu)
        self.grid.itemDoubleClicked.connect(lambda it: self._accept_item(it))
        self.grid.itemSelectionChanged.connect(self._sel_changed)
        split.addWidget(self.grid)
        split.setStretchFactor(1, 1)
        lay.addWidget(split, 1)

        self.info = QLabel("")
        self.info.setObjectName("muted")
        lay.addWidget(self.info)
        row = QHBoxLayout()
        row.addStretch(1)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.accepted.connect(self._ok)
        self.bb.rejected.connect(self.reject)
        row.addWidget(self.bb)
        lay.addLayout(row)
        self._regler_selection(multiple)

        self.timer = QTimer(self, interval=1)
        self.timer.timeout.connect(self._load_chunk)
        self.reload()

    def _regler_selection(self, multiple: bool) -> None:
        """Une image (défaut) ou plusieurs : mode de sélection de la grille et libellé du bouton de validation."""
        self.multiple = multiple
        self.grid.setSelectionMode(QAbstractItemView.ExtendedSelection if multiple else QAbstractItemView.SingleSelection)
        self.bb.button(QDialogButtonBox.Ok).setText(tr("Utiliser ces images") if multiple else tr("Utiliser cette image"))

    # -- contenu
    def reload(self, keep: str | None = None):
        files = self.data.list_files(self.sub)
        self._files = files
        dirs = set()
        for base in (self.data.img_user, self.data.img_root):
            b = base / self.sub
            for p in b.rglob("*"):
                if p.is_dir() and not p.name.startswith("."):
                    dirs.add(p.relative_to(b).as_posix())
        for f in files:
            parts = f.split("/")[1:-1]
            for i in range(1, len(parts) + 1):
                dirs.add("/".join(parts[:i]))
        cur = keep if keep is not None else self._current_folder()
        self.folders.blockSignals(True)
        self.folders.clear()
        self.folders.addItem(tr("Tout"))
        self.folders.item(0).setData(Qt.UserRole, "*")
        self.folders.addItem(tr("(racine)"))
        self.folders.item(1).setData(Qt.UserRole, "")
        for d in sorted(dirs, key=str.lower):
            it = QListWidgetItem("    " * d.count("/") + d.split("/")[-1])
            it.setData(Qt.UserRole, d)
            self.folders.addItem(it)
        idx = 0
        for i in range(self.folders.count()):
            if self.folders.item(i).data(Qt.UserRole) == cur:
                idx = i
        self.folders.setCurrentRow(idx)
        self.folders.blockSignals(False)
        self._populate()

    def _current_folder(self):
        it = self.folders.currentItem()
        return it.data(Qt.UserRole) if it else "*"

    def _populate(self, *_):
        folder = self._current_folder()
        self.grid.clear()
        self._queue = []
        sz = self.slider.value()
        self.grid.setIconSize(QSize(sz, sz))
        self.grid.setGridSize(QSize(sz + 28, sz + 46))
        blank = QPixmap(self.THUMB, self.THUMB)
        blank.fill(QColor("#2d2a28"))
        for rel in self._files:
            inner = rel.split("/", 1)[1]
            d = inner.rsplit("/", 1)[0] if "/" in inner else ""
            if folder != "*" and d != folder:
                continue
            it = QListWidgetItem(QIcon(blank), Path(rel).stem)
            it.setData(Qt.UserRole, rel)
            it.setToolTip(rel + "\n" + (tr("Vos fichiers (USERDATA)") if self.data.origin_of(rel) == "USERDATA" else tr("Fourni (DATA)")))
            it.setSizeHint(QSize(sz + 24, sz + 42))
            self.grid.addItem(it)
            self._queue.append(it)
        self._filter(self.search.text())
        self.timer.start()
        self.info.setText(tr("{n} image(s)", n=self.grid.count()))

    def _resize_thumbs(self, sz):
        self.grid.setIconSize(QSize(sz, sz))
        self.grid.setGridSize(QSize(sz + 28, sz + 46))
        for i in range(self.grid.count()):
            self.grid.item(i).setSizeHint(QSize(sz + 24, sz + 42))

    def _filter(self, text):
        t = text.lower().strip()
        for i in range(self.grid.count()):
            it = self.grid.item(i)
            it.setHidden(bool(t) and t not in it.text().lower() and t not in it.data(Qt.UserRole).lower())

    def _thumb_for(self, rel: str) -> QPixmap | None:
        p = self.data.abspath(rel)
        if not p or not p.exists():
            return None
        st = p.stat()
        key = hashlib.md5(f"{p}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()
        cf = self._cache_dir / f"{key}.png"
        if cf.exists():
            pm = QPixmap(str(cf))
            if not pm.isNull():
                return pm
        img = QImage(str(p))
        if img.isNull():
            return None
        img = img.scaled(self.THUMB - 8, self.THUMB - 8, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pm = QPixmap(self._checker)
        pp = QPainter(pm)
        pp.drawImage((self.THUMB - img.width()) // 2, (self.THUMB - img.height()) // 2, img)
        pp.end()
        pm.save(str(cf), "PNG")
        return pm

    def done(self, r):
        """Fenêtre fermée : on arrête de fabriquer des miniatures. Sans cela, la file continuait à tourner dans l'appli (la fenêtre reste enfant de la fenêtre
        principale) et, au premier usage (cache vide), bloquait l'interface par à-coups de ~200 ms pendant des dizaines de secondes."""
        self.timer.stop()
        self._queue = []
        super().done(r)

    def _load_chunk(self):
        """Fabrique des miniatures pendant ~15 ms au plus par passage (au moins une) : la fenêtre reste utilisable même quand le cache est vide."""
        debut = time.perf_counter()
        while self._queue:
            if time.perf_counter() - debut > 0.015:
                return
            it = self._queue.pop(0)
            try:
                pm = self._thumb_for(it.data(Qt.UserRole))
            except RuntimeError:       # item supprimé entre-temps
                continue
            if pm is not None:
                it.setIcon(QIcon(pm))
        self.timer.stop()

    # -- actions
    def _import_paths(self, paths):
        folder = self._current_folder()
        dossier = "" if folder in ("*", "") else folder
        last = None
        for f in paths:
            if Path(f).suffix.lower() in IMG_EXTS:
                last = self.data.import_image(f, self.sub, dossier)
        self.reload()
        if last:
            self._select(last)

    def _import(self):
        files, _ = QFileDialog.getOpenFileNames(self, tr("Importer des images"), "", "Images (*.png *.webp *.jpg *.jpeg *.bmp)")
        if files:
            self._import_paths(files)

    def _paste(self):
        img = QApplication.clipboard().image()
        if img.isNull():
            QMessageBox.information(self, tr("Coller"), tr("Le presse-papiers ne contient pas d'image."))
            return
        folder = self._current_folder()
        rel = self.data.import_qimage(img, "collage", self.sub, "" if folder in ("*", "") else folder)
        self.reload()
        self._select(rel)

    def _new_folder(self):
        name, ok = QInputDialog.getText(self, tr("Nouveau dossier"), tr("Nom du dossier (catégorie) :"))
        if ok and name.strip():
            cur = self._current_folder()
            base = self.data.img_user / self.sub / ("" if cur in ("*", "") else cur)
            (base / name.strip()).mkdir(parents=True, exist_ok=True)
            rel = (("" if cur in ("*", "") else cur + "/") + name.strip())
            self.reload(keep=rel)

    def _select(self, rel):
        for i in range(self.grid.count()):
            if self.grid.item(i).data(Qt.UserRole) == rel:
                self.grid.setCurrentRow(i)
                self.grid.scrollToItem(self.grid.item(i))
                return

    def _menu(self, pos):
        it = self.grid.itemAt(pos)
        if not it:
            return
        rel = it.data(Qt.UserRole)
        mine = self.data.origin_of(rel) == "USERDATA"
        m = QMenu(self)
        a_use = m.addAction(tr("Utiliser"))
        a_ren = m.addAction(tr("Renommer…"))
        a_del = m.addAction(tr("Supprimer…"))
        a_ren.setEnabled(mine)
        a_del.setEnabled(mine)
        if not mine:
            a_ren.setToolTip(tr("Fichier fourni : copiez-le dans vos images pour le modifier"))
        r = m.exec(self.grid.mapToGlobal(pos))
        if r == a_use:
            self._accept_item(it)
        elif r == a_ren:
            p = self.data.abspath(rel)
            name, ok = QInputDialog.getText(self, tr("Renommer"), tr("Nouveau nom :"), text=p.stem)
            if ok and name.strip():
                dest = p.with_name(name.strip() + p.suffix)
                if dest.exists():
                    QMessageBox.warning(self, tr("Renommer"), tr("Ce nom existe déjà."))
                else:
                    p.rename(dest)
                    self.reload()
        elif r == a_del:
            if confirmer(self, tr("Supprimer"), tr("Supprimer « {f} » de la bibliothèque ?\nLes cartes qui l'utilisent afficheront « image introuvable ».", f=Path(rel).name)):
                self.data.abspath(rel).unlink(missing_ok=True)
                self.reload()

    def _sel_changed(self):
        if self.multiple and len(self.grid.selectedItems()) > 1:
            self.info.setText(tr("{n} images sélectionnées", n=len(self.grid.selectedItems())))
            return
        it = self.grid.currentItem()
        if it and it.isSelected():
            rel = it.data(Qt.UserRole)
            img = QImage(str(self.data.abspath(rel)))
            self.info.setText(tr("{rel}   ·   {w} × {h} px", rel=rel, w=img.width(), h=img.height()))

    def _accept_item(self, it):
        self.selected = it.data(Qt.UserRole)
        self.selected_all = [self.selected]
        self.accept()

    def _ok(self):
        if self.multiple and self.grid.selectedItems():
            self.selected_all = [it.data(Qt.UserRole) for it in self.grid.selectedItems() if it.data(Qt.UserRole)]
            self.selected = self.selected_all[0]
            self.accept()
            return
        it = self.grid.currentItem()
        if it and it.isSelected():
            self._accept_item(it)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self._import_paths([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])


def choisir_images(data, parent, titre: str = "", multiple: bool = False) -> list[str]:
    """Le geste unique pour choisir des images : la bibliothèque d'images (miniatures, recherche, dossiers, import, collage). Renvoie les chemins complets des fichiers
    choisis (liste vide si l'on annule) : l'appelant les copie là où il en a besoin (pack, collection…), comme avant avec le sélecteur de fichiers."""
    dlg = LibraryDialog(data, data.dossier_images(), titre or tr("Bibliothèque d'images"), parent, multiple=multiple)
    if not dlg.exec():
        return []
    return [str(data.abspath(rel)) for rel in dlg.selected_all if rel]
