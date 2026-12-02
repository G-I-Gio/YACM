"""Boîtes de dialogue : dégradés, bibliothèque d'images, application d'un style."""
from __future__ import annotations

import copy
import hashlib
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QColorDialog, QComboBox, QDialog,
                               QDialogButtonBox, QDoubleSpinBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton,
                               QRadioButton, QSlider, QSplitter, QVBoxLayout, QWidget)

from .i18n import dname, tr
from .core import CATEGORIES, IMG_EXTS, path_label
from .render import make_font, paint_of
from .widgets import GOLD


# ============================================================================= dégradés
class StopBar(QWidget):
    """Barre verticale (haut des lettres → bas) avec des repères déplaçables."""

    changed = Signal()
    selectionChanged = Signal(int)

    def __init__(self, stops, parent=None):
        super().__init__(parent)
        self.stops = stops
        self.sel = 0
        self.setFixedWidth(70)
        self.setMinimumHeight(230)
        self.setMouseTracking(True)
        self._drag = False

    def _bar(self):
        return QRectF(8, 12, 30, self.height() - 24)

    def _y(self, pos):
        b = self._bar()
        return b.top() + pos * b.height()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        b = self._bar()
        g = QLinearGradient(0, b.top(), 0, b.bottom())
        for st in sorted(self.stops, key=lambda s: s["pos"]):
            g.setColorAt(st["pos"], QColor(st["couleur"]))
        p.setPen(QPen(QColor("#5a544c"), 1))
        p.setBrush(g)
        p.drawRoundedRect(b, 5, 5)
        for i, st in enumerate(self.stops):
            y = self._y(st["pos"])
            tri = QPainterPath()
            tri.moveTo(b.right() + 4, y)
            tri.lineTo(b.right() + 18, y - 8)
            tri.lineTo(b.right() + 18, y + 8)
            tri.closeSubpath()
            p.setPen(QPen(QColor(GOLD) if i == self.sel else QColor("#8d8576"), 2 if i == self.sel else 1))
            p.setBrush(QColor(st["couleur"]))
            p.drawPath(tri)

    def _nearest(self, y):
        best, bd = None, 12
        for i, st in enumerate(self.stops):
            d = abs(self._y(st["pos"]) - y)
            if d < bd:
                best, bd = i, d
        return best

    def mousePressEvent(self, e):
        y = e.position().y()
        i = self._nearest(y)
        if i is None:
            b = self._bar()
            pos = min(1.0, max(0.0, (y - b.top()) / b.height()))
            self.stops.append({"pos": round(pos, 3), "couleur": self.color_at(pos)})
            i = len(self.stops) - 1
            self.changed.emit()
        self.sel = i
        self._drag = True
        self.selectionChanged.emit(i)
        self.update()

    def mouseMoveEvent(self, e):
        if self._drag:
            b = self._bar()
            self.stops[self.sel]["pos"] = round(min(1.0, max(0.0, (e.position().y() - b.top()) / b.height())), 3)
            self.changed.emit()
            self.update()

    def mouseReleaseEvent(self, _e):
        self._drag = False

    def color_at(self, pos):
        st = sorted(self.stops, key=lambda s: s["pos"])
        if pos <= st[0]["pos"]:
            return st[0]["couleur"]
        if pos >= st[-1]["pos"]:
            return st[-1]["couleur"]
        for a, b in zip(st, st[1:]):
            if a["pos"] <= pos <= b["pos"]:
                t = (pos - a["pos"]) / max(1e-6, b["pos"] - a["pos"])
                ca, cb = QColor(a["couleur"]), QColor(b["couleur"])
                return QColor(int(ca.red() + (cb.red() - ca.red()) * t), int(ca.green() + (cb.green() - ca.green()) * t),
                              int(ca.blue() + (cb.blue() - ca.blue()) * t)).name()
        return st[0]["couleur"]


class SamplePreview(QWidget):
    """Texte d'exemple peint avec le dégradé (vertical, comme sur la carte)."""

    def __init__(self, get_value, parent=None):
        super().__init__(parent)
        self.get_value = get_value
        self.setMinimumSize(300, 150)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        p.fillRect(self.rect(), QColor("#000000"))
        f = make_font("Garamond", 74)
        path = QPainterPath()
        path.addText(0, 0, f, "TRÉSOR")
        r = path.boundingRect()
        cap = 74 * 0.66
        base = self.height() / 2 + cap / 2
        path.translate(self.width() / 2 - r.center().x(), base)
        p.setPen(Qt.NoPen)
        p.setBrush(paint_of(self.get_value(), base - cap, base))
        p.drawPath(path)


class GradientDialog(QDialog):
    def __init__(self, data, peinture: dict, parent=None):
        super().__init__(parent)
        self.data = data
        self.setWindowTitle(tr("Éditeur de dégradé"))
        self.setMinimumSize(640, 440)
        self.value = copy.deepcopy(peinture)
        self.stops = self.value["stops"]
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.bar = StopBar(self.stops)
        self.bar.changed.connect(self._changed)
        self.bar.selectionChanged.connect(self._sel)
        top.addWidget(self.bar)
        col = QVBoxLayout()
        self.sample = SamplePreview(lambda: self.value)
        col.addWidget(self.sample, 1)
        info = QLabel(tr("Le haut de la barre = le haut des lettres. Cliquez sur la barre pour ajouter un repère, "
                      "glissez pour le déplacer."))
        info.setObjectName("muted")
        info.setWordWrap(True)
        col.addWidget(info)
        row = QHBoxLayout()
        self.btn_col = QPushButton(tr("Couleur du repère…"))
        self.btn_col.clicked.connect(self._pick)
        self.sp_pos = QDoubleSpinBox()
        self.sp_pos.setRange(0, 100)
        self.sp_pos.setSuffix(" %")
        self.sp_pos.valueChanged.connect(self._pos_edit)
        b_del = QPushButton(tr("Supprimer le repère"))
        b_del.clicked.connect(self._del)
        b_inv = QPushButton(tr("Inverser"))
        b_inv.clicked.connect(self._invert)
        for w in (self.btn_col, self.sp_pos, b_del, b_inv):
            row.addWidget(w)
        col.addLayout(row)
        top.addLayout(col, 1)
        lay.addLayout(top, 1)
        nm = QHBoxLayout()
        nm.addWidget(QLabel(tr("Nom :")))
        self.ed_name = QLineEdit(self.value.get("nom", tr("Mon dégradé")))
        nm.addWidget(self.ed_name, 1)
        self.chk_save = QCheckBox(tr("Enregistrer dans mes dégradés (USERDATA/DEGRADES)"))
        self.chk_save.setChecked(True)
        nm.addWidget(self.chk_save)
        lay.addLayout(nm)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._sel(0)

    def _changed(self):
        self.sample.update()
        self._sel(self.bar.sel, from_bar=True)

    def _sel(self, i, from_bar=False):
        if i >= len(self.stops):
            return
        st = self.stops[i]
        self.sp_pos.blockSignals(True)
        self.sp_pos.setValue(st["pos"] * 100)
        self.sp_pos.blockSignals(False)
        self.btn_col.setStyleSheet(f"border-left: 22px solid {st['couleur']};")
        self.bar.update()

    def _pick(self):
        st = self.stops[self.bar.sel]
        c = QColorDialog.getColor(QColor(st["couleur"]), self, tr("Couleur du repère"))
        if c.isValid():
            st["couleur"] = c.name()
            self._changed()

    def _pos_edit(self, v):
        self.stops[self.bar.sel]["pos"] = round(v / 100, 3)
        self.sample.update()
        self.bar.update()

    def _del(self):
        if len(self.stops) > 2:
            del self.stops[self.bar.sel]
            self.bar.sel = 0
            self._changed()

    def _invert(self):
        for st in self.stops:
            st["pos"] = round(1 - st["pos"], 3)
        self._changed()

    def result_value(self) -> dict:
        v = copy.deepcopy(self.value)
        v["nom"] = self.ed_name.text().strip() or tr("Mon dégradé")
        v["stops"] = sorted(v["stops"], key=lambda s: s["pos"])
        return v

    def accept(self):
        v = self.result_value()
        if self.chk_save.isChecked():
            self.data.save_degrade(v, v["nom"])
        super().accept()


# ============================================================================= bibliothèque d'images
def _checker(size=256, sq=12) -> QPixmap:
    pm = QPixmap(size, size)
    p = QPainter(pm)
    for y in range(0, size, sq):
        for x in range(0, size, sq):
            p.fillRect(x, y, sq, sq, QColor("#3b3835") if ((x // sq + y // sq) % 2) else QColor("#2d2a28"))
    p.end()
    return pm


class LibraryDialog(QDialog):
    """Explorateur visuel : sous-dossiers = catégories, miniatures, recherche, import, collage, glisser-déposer."""

    THUMB = 256

    def __init__(self, data, sub="ILLUSTRATIONS", title=tr("Bibliothèque d'images"), parent=None, with_color_option=False):
        super().__init__(parent)
        self.data, self.sub = data, sub
        self.setWindowTitle(title)
        self.resize(980, 640)
        self.setAcceptDrops(True)
        self.selected: str | None = None
        self.chosen_color = None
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
        self.grid.setSelectionMode(QAbstractItemView.SingleSelection)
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
        if with_color_option:
            b_col = QPushButton(tr("Couleur unie…"))
            b_col.clicked.connect(self._pick_color)
            row.addWidget(b_col)
        row.addStretch(1)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText(tr("Utiliser cette image"))
        self.bb.accepted.connect(self._ok)
        self.bb.rejected.connect(self.reject)
        row.addWidget(self.bb)
        lay.addLayout(row)

        self.timer = QTimer(self, interval=1)
        self.timer.timeout.connect(self._load_chunk)
        self.reload()

    # -- contenu
    def reload(self, keep: str | None = None):
        files = self.data.list_files(self.sub)
        self._files = files
        dirs = set()
        for base in (self.data.user, self.data.root):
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

    def _load_chunk(self):
        for _ in range(4):
            if not self._queue:
                self.timer.stop()
                return
            it = self._queue.pop(0)
            try:
                pm = self._thumb_for(it.data(Qt.UserRole))
            except RuntimeError:       # item supprimé entre-temps
                continue
            if pm is not None:
                it.setIcon(QIcon(pm))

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
            base = self.data.user / self.sub / ("" if cur in ("*", "") else cur)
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
            if QMessageBox.question(self, tr("Supprimer"), tr("Supprimer « {f} » de la bibliothèque ?\nLes cartes qui l'utilisent afficheront « image introuvable ».", f=Path(rel).name)) == QMessageBox.Yes:
                self.data.abspath(rel).unlink(missing_ok=True)
                self.reload()

    def _sel_changed(self):
        it = self.grid.currentItem()
        if it and it.isSelected():
            rel = it.data(Qt.UserRole)
            img = QImage(str(self.data.abspath(rel)))
            self.info.setText(f"{rel}   ·   {img.width()} × {img.height()} px")

    def _accept_item(self, it):
        self.selected = it.data(Qt.UserRole)
        self.accept()

    def _ok(self):
        it = self.grid.currentItem()
        if it and it.isSelected():
            self._accept_item(it)

    def _pick_color(self):
        c = QColorDialog.getColor(QColor("#cbbf9f"), self, tr("Couleur unie"))
        if c.isValid():
            self.chosen_color = c.name()
            self.accept()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self._import_paths([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])


# ============================================================================= appliquer un style
class ApplyStyleDialog(QDialog):
    def __init__(self, data, card: dict, style_id: str | None = None, parent=None):
        super().__init__(parent)
        self.data, self.card = data, card
        self.setWindowTitle(tr("Appliquer un style"))
        self.setMinimumWidth(700)
        lay = QVBoxLayout(self)
        origin = card.get("style_origine") or {}
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Style :")))
        self.cb = QComboBox()
        grp = None
        for sid, st in data.styles.items():
            self.cb.addItem(f"{tr(st.get('groupe', ''))} · {dname(st)}" + (tr("   (à vous)") if st.get("_origine") == "USERDATA" else ""), sid)
        self.cb.setCurrentIndex(max(0, self.cb.findData(style_id or origin.get("id"))))
        self.cb.currentIndexChanged.connect(lambda *_: self._type_changed())
        row.addWidget(self.cb, 1)
        lay.addLayout(row)
        info = QLabel(tr("Style d'origine de la carte : <b>{nom}</b>. Le style est <b>copié</b> dans la carte : la modifier ensuite ne change pas le style.", nom=origin.get("nom", "—")))
        info.setWordWrap(True)
        info.setObjectName("muted")
        lay.addWidget(info)
        self.warn = QLabel()
        self.warn.setWordWrap(True)
        self.warn.setStyleSheet("color:#f0a25a;")
        lay.addWidget(self.warn)
        lay.addSpacing(6)
        diffs = data.style_diff(card, origin.get("id"))
        self.checks: dict[str, QCheckBox] = {}
        for cid, label in CATEGORIES:
            r = QHBoxLayout()
            chk = QCheckBox(tr(label))
            chk.setChecked(True)
            self.checks[cid] = chk
            r.addWidget(chk)
            if diffs.get(cid):
                w = QLabel(tr("⚠  Des éléments diffèrent du style d'origine"))
                w.setStyleSheet("color:#f0a25a;")
                w.setToolTip(tr("Modifiés dans cette carte :") + "\n• " + "\n• ".join(path_label(p) for p in diffs[cid]))
                r.addWidget(w)
            r.addStretch(1)
            lay.addLayout(r)
        lay.addSpacing(8)
        self.r_keep = QRadioButton(tr("Conserver mes éléments modifiés (recommandé)"))
        self.r_keep.setChecked(True)
        self.r_reset = QRadioButton(tr("Tout réinitialiser, y compris mes modifications"))
        lay.addWidget(self.r_keep)
        lay.addWidget(self.r_reset)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setObjectName("muted")
        lay.addWidget(self.note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(tr("Appliquer"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.r_keep.toggled.connect(lambda *_: self._note())
        self._type_changed()

    def changes_type(self) -> bool:
        st = self.data.styles.get(self.cb.currentData()) or {}
        return st.get("type", self.card.get("type")) != self.card.get("type")

    def _type_changed(self):
        ch = self.changes_type()
        if ch:
            st = self.data.styles[self.cb.currentData()]
            t = self.data.types.get(st.get("type"), {})
            self.warn.setText(tr("⚠  Changement de type de carte : la carte devient « {nom} ». Cochez ci-dessous ce qui vient du nouveau style.", nom=dname(t) if t else st.get("type", "")))
        self.warn.setVisible(ch)
        self._note()

    def _note(self):
        if self.r_reset.isChecked():
            self.note.setText(tr("« Tout réinitialiser » remet aussi les textes et les données (restriction, niveau…) à ceux du style ; vos objets libres restent."))
        else:
            self.note.setText(tr("Les textes, l'illustration et vos objets libres ne sont jamais modifiés.") if not self.changes_type()
                              else tr("Textes, objets libres et données sont conservés sauf avec « Tout réinitialiser » (les textes sont alors remis à neuf ; vos objets libres restent)."))

    def result_values(self):
        return (self.cb.currentData(), {c for c, k in self.checks.items() if k.isChecked()}, self.r_reset.isChecked())


# ============================================================================= export du deck
class GridPreview(QWidget):
    """Schéma de la planche : emplacements remplis (cartes) et vides."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows, self.cols, self.used, self.over = 7, 10, 0, 0
        self.setMinimumHeight(150)

    def set_state(self, rows, cols, used, over):
        self.rows, self.cols, self.used, self.over = rows, cols, used, over
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = max(1, self.rows * self.cols)
        gap = 3
        cw = (self.width() - 2) / self.cols
        ch = (self.height() - 2) / self.rows
        s = max(4.0, min(cw * 1152 / 768, ch) * 1.0)
        w = min(cw - gap, (ch - gap) * 768 / 1152)
        h = w * 1152 / 768
        ox = (self.width() - self.cols * (w + gap) + gap) / 2
        oy = (self.height() - self.rows * (h + gap) + gap) / 2
        for i in range(n):
            x, y = ox + (i % self.cols) * (w + gap), oy + (i // self.cols) * (h + gap)
            p.setPen(QPen(QColor("#4a453f"), 1))
            p.setBrush(QColor(GOLD) if i < self.used else QColor("#1b1918"))
            p.drawRoundedRect(QRectF(x, y, w, h), 2, 2)


class ExportDialog(QDialog):
    """Fenêtre d'export unique : carte courante, planche du deck, PNG individuels."""

    def __init__(self, data, files, card, card_stem, parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QSpinBox
        from .deck import sheet_plan
        self._plan = sheet_plan
        self.data, self.files, self.card, self.card_stem = data, files, card, card_stem
        self.deck = data.deck()
        g = self.deck["grille"]
        ex = self.deck.get("export", {})
        self.setWindowTitle(tr("Exporter — {deck}", deck=self.deck["nom"]))
        self.setMinimumWidth(660)
        lay = QVBoxLayout(self)

        self.chk_card = QCheckBox(tr("Carte courante en PNG"))
        self.chk_card.setChecked(ex.get("carte", True))
        self.chk_all = QCheckBox(tr("PNG individuels du deck ({n}), numérotés dans l'ordre du deck", n=len(files)))
        self.chk_all.setChecked(ex.get("individuels", False))
        self.chk_sheet = QCheckBox(tr("Planche du deck ({n} carte(s))", n=len(files)))
        self.chk_sheet.setChecked(ex.get("planche", True))
        for c in (self.chk_card, self.chk_all, self.chk_sheet):
            c.toggled.connect(self._update)
        lay.addWidget(self.chk_card)
        lay.addWidget(self.chk_all)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Échelle des PNG :")))
        self.cb_scale = QComboBox()
        self.cb_scale.addItem(tr("768 × 1152  (1×)"), 1.0)
        self.cb_scale.addItem(tr("1536 × 2304  (2×)"), 2.0)
        self.cb_scale.setCurrentIndex(1 if ex.get("echelle", 1.0) == 2.0 else 0)
        row.addWidget(self.cb_scale)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addSpacing(6)
        lay.addWidget(self.chk_sheet)

        # --- options de la planche
        self.box_sheet = QWidget()
        sl = QVBoxLayout(self.box_sheet)
        sl.setContentsMargins(26, 0, 0, 0)
        r = QHBoxLayout()
        self.sp_rows, self.sp_cols = QSpinBox(), QSpinBox()
        for sp, v in ((self.sp_rows, g["lignes"]), (self.sp_cols, g["colonnes"])):
            sp.setRange(1, 30)
            sp.setValue(v)
            sp.valueChanged.connect(self._update)
        r.addWidget(QLabel(tr("Lignes")))
        r.addWidget(self.sp_rows)
        r.addWidget(QLabel(tr("Colonnes")))
        r.addWidget(self.sp_cols)
        r.addSpacing(16)
        r.addWidget(QLabel(tr("Fond")))
        self.bg = g["fond"]
        self.btn_bg = QPushButton("  ")
        self.btn_bg.setFixedWidth(60)
        self.btn_bg.clicked.connect(self._pick_bg)
        r.addWidget(self.btn_bg)
        r.addStretch(1)
        sl.addLayout(r)
        self.chk_tts = QCheckBox(tr("Réduire automatiquement pour TTS (8064 px maximum par côté)"))
        self.chk_tts.setChecked(g["limite_tts"])
        self.chk_tts.toggled.connect(self._update)
        sl.addWidget(self.chk_tts)
        self.lbl_warn = QLabel("")
        self.lbl_warn.setWordWrap(True)
        self.lbl_warn.setStyleSheet("color:#f0a25a;")
        sl.addWidget(self.lbl_warn)
        self.grid = GridPreview()
        sl.addWidget(self.grid)
        self.lbl_info = QLabel("")
        self.lbl_info.setObjectName("muted")
        self.lbl_info.setWordWrap(True)
        sl.addWidget(self.lbl_info)
        r = QHBoxLayout()
        r.addWidget(QLabel(tr("Nom de la planche :")))
        self.ed_name = QLineEdit(ex.get("nom_planche", ""))
        self.ed_name.setPlaceholderText(tr("DECK_AAAAMMJJ-HHMMSS"))
        r.addWidget(self.ed_name, 1)
        sl.addLayout(r)
        lay.addWidget(self.box_sheet)

        # --- destination
        lay.addSpacing(6)
        self.default_dir = data.user / "EXPORTS" / (data.project.name if data.project else "carte")
        last = ex.get("dossier")
        self.custom = bool(last)
        self.ed_dir = QLineEdit(last or str(self.default_dir))
        self.ed_dir.textEdited.connect(self._dir_edited)
        b = QPushButton(tr("Parcourir…"))
        b.clicked.connect(self._pick_dir)
        b_def = QPushButton(tr("Dossier par défaut"))
        b_def.clicked.connect(self._reset_dir)
        r = QHBoxLayout()
        r.addWidget(QLabel(tr("Destination :")))
        r.addWidget(self.ed_dir, 1)
        r.addWidget(b)
        r.addWidget(b_def)
        lay.addLayout(r)
        self.lbl_dest = QLabel("")
        self.lbl_dest.setObjectName("muted")
        self.lbl_dest.setWordWrap(True)
        lay.addWidget(self.lbl_dest)

        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.button(QDialogButtonBox.Close).setText(tr("Fermer"))
        self.btn_go = bb.addButton(tr("Exporter"), QDialogButtonBox.AcceptRole)
        self.btn_go.setObjectName("accent")
        self.btn_go.clicked.connect(self._export)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._update()

    # -- interface
    def _pick_bg(self):
        c = QColorDialog.getColor(QColor(self.bg), self, tr("Couleur de fond de la planche"))
        if c.isValid():
            self.bg = c.name()
            self._update()

    def _dir_edited(self, _t):
        self.custom = Path(self.ed_dir.text()) != self.default_dir
        self._update()

    def _pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, tr("Choisir le dossier d'export"), self.ed_dir.text())
        if d:
            self.ed_dir.setText(d)
            self.custom = Path(d) != self.default_dir
            self._update()

    def _reset_dir(self):
        self.ed_dir.setText(str(self.default_dir))
        self.custom = False
        self._update()

    def _update(self, *_):
        r, c, tts = self.sp_rows.value(), self.sp_cols.value(), self.chk_tts.isChecked()
        self.box_sheet.setVisible(self.chk_sheet.isChecked())
        pl = self._plan(len(self.files), r, c, tts)
        self.btn_bg.setStyleSheet(f"background:{self.bg}; border:1px solid #6a6258;")
        warns = []
        if tts and pl["hors_tts"]:
            warns.append("⚠ Hors dimensions TTS (maximum 7 lignes × 10 colonnes) : la planche sera réduite pour tenir dans 8064 px.")
        if pl["overflow"]:
            warns.append(f"⚠ {pl['overflow']} carte(s) ne tiennent pas dans la grille et ne seront pas exportées.")
        self.lbl_warn.setText("\n".join(warns))
        self.grid.set_state(r, c, pl["used"], pl["overflow"])
        w, h = pl["size"]
        self.lbl_info.setText(tr("{u} carte(s) / {s} emplacements — planche {w} × {h} px", u=pl["used"], s=pl["slots"], w=w, h=h)
                              + (tr(" (échelle {p})", p=f"{pl['scale']:.0%}") if pl["reduit"] else "")
                              + "\n" + tr("Dans TTS : largeur {c}, hauteur {r}, nombre de cartes {u}.", c=c, r=r, u=pl["used"]))
        if self.custom:
            self.lbl_dest.setText(tr("Les fichiers seront écrits directement dans ce dossier."))
        else:
            self.lbl_dest.setText(tr("Un sous-dossier daté AAAAMMJJ-HHMMSS sera créé à chaque export."))
        any_ = self.chk_card.isChecked() or self.chk_all.isChecked() or self.chk_sheet.isChecked()
        self.btn_go.setEnabled(any_ and (bool(self.files) or self.chk_card.isChecked()))
        if not self.files:
            self.chk_all.setEnabled(False)
            self.chk_sheet.setEnabled(False)

    def _save_choices(self):
        self.deck["grille"] = {"lignes": self.sp_rows.value(), "colonnes": self.sp_cols.value(), "fond": self.bg,
                               "limite_tts": self.chk_tts.isChecked()}
        self.deck["export"] = {"carte": self.chk_card.isChecked(), "individuels": self.chk_all.isChecked(),
                               "planche": self.chk_sheet.isChecked(), "echelle": self.cb_scale.currentData(),
                               "nom_planche": self.ed_name.text().strip(),
                               "dossier": self.ed_dir.text() if self.custom else ""}
        self.data.save_deck(self.deck)

    # -- export
    def _export(self):
        import time
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtWidgets import QProgressDialog
        from .core import slugify
        from .deck import export_sheet
        from .render import render_card

        self._save_choices()
        stamp = time.strftime("%Y%m%d-%H%M%S")
        base = Path(self.ed_dir.text().strip() or self.default_dir)
        out = base if self.custom else base / stamp
        scale = self.cb_scale.currentData()
        n_total = (1 if self.chk_card.isChecked() else 0) + (len(self.files) if self.chk_all.isChecked() else 0) \
            + (len(self.files) if self.chk_sheet.isChecked() else 0)
        width = max(2, len(str(len(self.files))))
        card_name = f"{slugify(self.card_stem)}.png"
        sheet_name = (slugify(self.ed_name.text()) if self.ed_name.text().strip() else f"DECK_{stamp}") + ".png"
        targets = []
        if self.chk_card.isChecked():
            targets.append(out / card_name)
        if self.chk_sheet.isChecked():
            targets.append(out / sheet_name)
        if self.chk_all.isChecked():
            targets += [out / "cartes" / f"{i:0{width}d}_{p.stem}.png" for i, p in enumerate(self.files, 1)]
        if self.custom:
            exist = [t for t in targets if t.exists()]
            if exist and QMessageBox.question(
                    self, tr("Fichiers existants"), tr("{n} fichier(s) existent déjà dans la destination et seront remplacés. Continuer ?", n=len(exist)),
                    QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
                return
        pd = QProgressDialog(tr("Export en cours…"), tr("Annuler"), 0, max(1, n_total), self)
        pd.setWindowModality(Qt.WindowModal)
        pd.setMinimumDuration(0)
        done = [0]

        class Cancelled(Exception):
            pass

        def tick(label=""):
            done[0] += 1
            pd.setValue(min(done[0], pd.maximum()))
            if label:
                pd.setLabelText(label)
            QApplication.processEvents()
            if pd.wasCanceled():
                raise Cancelled()

        result = []
        try:
            out.mkdir(parents=True, exist_ok=True)
            if self.chk_card.isChecked():
                render_card(self.card, self.data, scale=scale).save(str(out / card_name), "PNG")
                tick(tr("Carte courante…"))
                result.append(f"• {card_name}")
            if self.chk_all.isChecked():
                (out / "cartes").mkdir(exist_ok=True)
                for i, p in enumerate(self.files, 1):
                    render_card(self.data.load_card(p), self.data, scale=scale).save(
                        str(out / "cartes" / f"{i:0{width}d}_{p.stem}.png"), "PNG")
                    tick(tr("PNG individuels… {i}/{n}", i=i, n=len(self.files)))
                result.append(tr("• cartes/ ({n} PNG)", n=len(self.files)))
            if self.chk_sheet.isChecked():
                pl = export_sheet(self.data, self.files, self.sp_rows.value(), self.sp_cols.value(), self.bg,
                                  self.chk_tts.isChecked(), out / sheet_name, lambda i, n: tick(tr("Planche… {i}/{n}", i=i + 1, n=n)))
                result.append(tr("• {f} — {w} × {h} px (TTS : largeur {c}, hauteur {r}, {u} cartes)", f=sheet_name, w=pl["size"][0],
                                 h=pl["size"][1], c=self.sp_cols.value(), r=self.sp_rows.value(), u=pl["used"]))
        except Cancelled:
            return
        except Exception as exc:
            pd.cancel()
            QMessageBox.warning(self, tr("Export impossible"), str(exc))
            return
        pd.setValue(pd.maximum())
        box = QMessageBox(self)
        box.setWindowTitle(tr("Export terminé"))
        box.setText(f"{out}\n\n" + "\n".join(result))
        b_open = box.addButton(tr("Ouvrir le dossier"), QMessageBox.ActionRole)
        box.addButton(tr("Fermer"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() == b_open:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))
        self.accept()
