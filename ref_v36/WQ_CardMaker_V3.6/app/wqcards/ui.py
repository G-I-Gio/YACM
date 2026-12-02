"""Fenêtre principale de l'éditeur."""
from __future__ import annotations

import copy
import re
import unicodedata
from datetime import datetime
from pathlib import Path

import time

from PySide6.QtCore import QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (QCursor, QPen, QAction, QColor, QDesktopServices, QFont, QIcon, QImage, QKeySequence, QPalette,
                           QPixmap, QShortcut)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu,
                               QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSlider, QSpinBox, QSplitter,
                               QTabWidget, QToolBar, QToolButton, QVBoxLayout, QWidget, QColorDialog, QDoubleSpinBox, QInputDialog)

from . import i18n
from .i18n import N_, dname, tr
from .core import CARD_EXT, Data
from .modules import get_path, set_path
from .dialogs import ApplyStyleDialog, ExportDialog, LibraryDialog
from .render import render_card, strip_markup
from .interface import Panels
from .widgets import GOLD, FontCombo, _row, _spin, PeintureButton, Preview, ReorderList, RichEdit, Section

QSS = """
* { font-family: 'Segoe UI', 'Noto Sans', 'DejaVu Sans', sans-serif; font-size: 13px; }
QMainWindow, QWidget#root { background: #232120; }
QWidget { color: #ece4d2; }
QToolBar { background: #1a1918; border: none; border-bottom: 1px solid #3a3632; padding: 6px 10px; spacing: 6px; }
QToolBar QToolButton { background: transparent; color: #ece4d2; padding: 7px 13px; border-radius: 6px; border: 1px solid transparent; }
QToolBar QToolButton:hover { background: #2f2c29; border-color: #4a453f; }
QToolBar QToolButton#primary { background: #c9a24b; color: #1a1612; font-weight: 600; }
QToolBar QToolButton#primary:hover { background: #d9b45e; }
QToolBar::separator { background: #3a3632; width: 1px; margin: 4px 6px; }
QFrame#section { background: #2b2826; border: 1px solid #3a3632; border-radius: 10px; }
QLabel#sectionTitle { color: #c9a24b; font-size: 11px; font-weight: 700; letter-spacing: 2px; }
QLabel#fieldLabel { color: #b9b0a0; font-size: 12px; }
QLabel#muted { color: #8d8576; font-size: 11px; }
QLabel#status { color: #b9b0a0; padding: 6px 12px; background: #1a1918; border-top: 1px solid #3a3632; }
QLabel#warn { color: #f0a25a; }
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QListWidget {
    background: #1b1918; border: 1px solid #423d38; border-radius: 6px; padding: 5px 8px;
    selection-background-color: #8a6d2b; selection-color: #fff; }
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: #c9a24b; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: #1b1918; border: 1px solid #423d38; selection-background-color: #4a3d1c; padding: 4px; }
QPushButton { background: #35312d; border: 1px solid #4a453f; border-radius: 6px; padding: 6px 12px; }
QPushButton:hover { background: #413c37; border-color: #6a6258; }
QPushButton:disabled { color: #6f685c; background: #2a2724; }
QPushButton#accent { background: #c9a24b; color: #1a1612; border-color: #c9a24b; font-weight: 600; }
QPushButton#accent:hover { background: #d9b45e; }
QToolButton#fmtButton { background: #35312d; border: 1px solid #4a453f; border-radius: 5px; }
QToolButton#fmtButton:checked { background: #c9a24b; color: #1a1612; border-color: #c9a24b; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #5a544c; background: #1b1918; }
QCheckBox::indicator:checked { background: #c9a24b; border-color: #c9a24b; image: url("@CHECK@"); }
QSlider::groove:horizontal { height: 4px; background: #423d38; border-radius: 2px; }
QSlider::handle:horizontal { background: #c9a24b; width: 14px; margin: -6px 0; border-radius: 7px; }
QSlider::sub-page:horizontal { background: #8a6d2b; border-radius: 2px; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #4a453f; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QListWidget { padding: 6px; }
QListWidget::item { padding: 6px; border-radius: 8px; color: #cfc7b6; }
QListWidget::item:selected { background: #3a3123; border: 1px solid #c9a24b; color: #fff; }
QListWidget::item:hover:!selected { background: #2f2c29; }
QSplitter::handle { background: #1a1918; }
QMenu { background: #2b2826; border: 1px solid #4a453f; padding: 4px; }
QMenu::item { padding: 6px 18px; border-radius: 4px; }
QMenu::item:selected { background: #4a3d1c; }
QSpinBox, QDoubleSpinBox { padding-right: 26px; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 22px;
    border-left: 1px solid #423d38; border-bottom: 1px solid #423d38; border-top-right-radius: 6px; background: #35312d; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 22px;
    border-left: 1px solid #423d38; border-bottom-right-radius: 6px; background: #35312d; }
QSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover { background: #5a4a22; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url("@UP@"); width: 10px; height: 10px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url("@DOWN@"); width: 10px; height: 10px; }
QComboBox::drop-down { border-left: 1px solid #423d38; width: 26px; }
QComboBox::down-arrow { image: url("@DOWN@"); width: 10px; height: 10px; }
QToolTip { background: #1a1918; color: #ece4d2; border: 1px solid #c9a24b; padding: 4px; }
QTabWidget::pane { border: none; }
QTabBar::tab { background: #1f1d1c; color: #b9b0a0; padding: 8px 18px; border: 1px solid #3a3632; border-bottom: none;
               border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 2px; }
QTabBar::tab:selected { background: #2b2826; color: #c9a24b; }
QToolButton#chip { background: #35312d; border: 1px solid #4a453f; border-radius: 14px; min-width: 28px; min-height: 28px; font-weight: 700; }
QToolButton#chip:checked { background: #c9a24b; color: #1a1612; border-color: #c9a24b; }
QToolButton#chip:disabled { color: #6f685c; }
"""


def slugify(text: str, fallback="carte") -> str:
    t = unicodedata.normalize("NFKD", strip_markup(text)).encode("ascii", "ignore").decode()
    t = re.sub(r"[^A-Za-z0-9]+", "_", t).strip("_").lower()
    return t[:60] or fallback


def _arrow_icons(cache: Path) -> tuple[str, str]:
    """Flèches claires dessinées une fois pour toutes (le thème sombre ne les fournit pas)."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QPainter, QPainterPath
    cache.mkdir(parents=True, exist_ok=True)
    out = []
    for name, up in (("up", True), ("down", False)):
        f = cache / f"arrow_{name}.png"
        pm = QPixmap(20, 20)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        pts = [(4, 13), (10, 6), (16, 13)] if up else [(4, 7), (10, 14), (16, 7)]
        path.moveTo(*pts[0])
        for pt in pts[1:]:
            path.lineTo(*pt)
        p.setPen(QPen(QColor("#e8dfc9"), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        p.end()
        pm.save(str(f), "PNG")
        out.append(f.as_posix())
    pm = QPixmap(16, 16)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor("#1a1612"), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.drawPolyline([QPointF(3.5, 8.5), QPointF(6.7, 11.7), QPointF(12.5, 4.8)])
    p.end()
    pm.save(str(cache / "check.png"), "PNG")
    return out[0], out[1]


def apply_theme(app: QApplication, cache_dir: Path | None = None):
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#232120"))
    pal.setColor(QPalette.WindowText, QColor("#ece4d2"))
    pal.setColor(QPalette.Base, QColor("#1b1918"))
    pal.setColor(QPalette.Text, QColor("#ece4d2"))
    pal.setColor(QPalette.Button, QColor("#35312d"))
    pal.setColor(QPalette.ButtonText, QColor("#ece4d2"))
    pal.setColor(QPalette.Highlight, QColor("#8a6d2b"))
    pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    app.setPalette(pal)
    up, down = _arrow_icons(Path(cache_dir) if cache_dir else Path.home() / ".wqcardmaker_cache")
    def q(path):  # chemin sûr pour url("...") : barres obliques, apostrophes/guillemets échappés
        return Path(path).as_posix().replace("\\", "/").replace('"', "%22")
    css = QSS.replace("@UP@", q(up)).replace("@DOWN@", q(down)).replace("@CHECK@", q(Path(up).parent / "check.png"))
    app.setStyleSheet(_safe_qss(css))


def _safe_qss(css: str) -> str:
    """Teste chaque règle séparément : une règle que Qt refuse (chemin d'image, version de Qt…) est remplacée par sa version
    sans image, ou écartée, au lieu de faire échouer toute la feuille de style. Les rejets sont écrits sur stderr."""
    import re as _re
    import sys as _sys
    from PySide6.QtCore import qInstallMessageHandler
    msgs: list[str] = []
    prev = qInstallMessageHandler(lambda t, c, m: msgs.append(m))
    try:
        probe = QWidget()

        def ok(rule: str) -> bool:
            msgs.clear()
            probe.setStyleSheet(rule)
            probe.ensurePolished()
            probe.style().polish(probe)
            return not any("parse" in m.lower() for m in msgs)

        good = []
        for chunk in css.split("}"):
            if not chunk.strip():
                continue
            rule = chunk + "}"
            if ok(rule):
                good.append(rule)
                continue
            plain = _re.sub(r"image:\s*url\([^)]*\);?", "", rule)
            if plain != rule and ok(plain):
                good.append(plain)
                print("[thème] image refusée par Qt, règle simplifiée :", rule.strip()[:70], file=_sys.stderr)
            else:
                print("[thème] règle refusée par Qt, ignorée :", rule.strip()[:90], file=_sys.stderr)
        probe.setStyleSheet("")
    finally:
        qInstallMessageHandler(prev)
    return "\n".join(good)


class MainWindow(QMainWindow):
    def __init__(self, data: Data):
        super().__init__()
        self.data = data
        self.card = data.new_card()
        self.path: Path | None = None
        self.dirty = False
        self._loading = False
        self._pl = False                      # chargement du panneau de propriétés
        self.sel: str | None = None
        self._thumbs: dict[tuple, QIcon] = {}
        self._thumb_queue: list[Path] = []
        self.report = None
        self.setWindowTitle(tr("Warhammer Quest 1995 — Éditeur de cartes"))
        self.resize(1560, 940)
        self._hist_reset()

        self.render_timer = QTimer(self, singleShot=True, interval=12)
        self.render_timer.timeout.connect(self._do_render)
        self.thumb_timer = QTimer(self, interval=15)
        self.thumb_timer.timeout.connect(self._thumb_step)

        self._build_toolbar()
        self._build_body()
        self._build_shortcuts()
        self.refresh_gallery()
        self.sync_ui()
        self.schedule_render()

    # ================================================================== historique (annuler / rétablir)
    def _hist_reset(self):
        self.hist = [copy.deepcopy(self.card)]
        self.hpos = 0
        self._hkey, self._htime = None, 0.0

    def commit(self, key: str | None = None):
        """À appeler après toute modification de self.card."""
        self.mark_dirty()
        now = time.monotonic()
        snap = copy.deepcopy(self.card)
        if key and key == self._hkey and now - self._htime < 0.4 and self.hpos > 0:
            self.hist[self.hpos] = snap
        else:
            del self.hist[self.hpos + 1:]
            self.hist.append(snap)
            self.hpos += 1
            if len(self.hist) > 150:
                self.hist.pop(0)
                self.hpos -= 1
        self._hkey, self._htime = key, now
        self._update_undo_actions()
        self.schedule_render()

    def _update_undo_actions(self):
        self.act_undo.setEnabled(self.hpos > 0)
        self.act_redo.setEnabled(self.hpos < len(self.hist) - 1)

    def action_undo(self):
        if self.hpos > 0:
            self.hpos -= 1
            self._restore()

    def action_redo(self):
        if self.hpos < len(self.hist) - 1:
            self.hpos += 1
            self._restore()

    def _restore(self):
        self.card = copy.deepcopy(self.hist[self.hpos])
        self._hkey = None
        if self.sel and not self.geom_of(self.sel):
            self.sel = None
        self.mark_dirty()
        self.sync_ui()
        self._update_undo_actions()
        self.schedule_render()

    # ================================================================== construction
    def _build_toolbar(self):
        tb = QToolBar()
        tb.setMovable(False)
        tb.setIconSize(QSize(16, 16))
        self.addToolBar(tb)

        def act(text, slot, shortcut=None, tip=None, name=None):
            a = QAction(text, self)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            a.setToolTip(tip or text)
            a.triggered.connect(slot)
            tb.addAction(a)
            if name:
                tb.widgetForAction(a).setObjectName(name)
            return a

        self.act_new = QAction(tr("＋  Nouvelle carte"), self)
        self.act_new.setShortcut(QKeySequence("Ctrl+N"))
        self.act_new.triggered.connect(lambda: self.action_new())
        self.new_menu = QMenu(self)
        self.new_menu.aboutToShow.connect(self._fill_new_menu)
        btn = QToolButton()
        btn.setDefaultAction(self.act_new)
        btn.setMenu(self.new_menu)
        btn.setPopupMode(QToolButton.MenuButtonPopup)
        btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
        tb.addWidget(btn)
        act(tr("Ouvrir…"), self.action_open_file, "Ctrl+O", tr("Ouvrir un projet de carte .wqcard (Ctrl+O)"))
        act(tr("Enregistrer"), self.action_save, "Ctrl+S", tr("Enregistrer le projet de carte (Ctrl+S)"))
        act(tr("Enregistrer sous…"), self.action_save_as, "Ctrl+Shift+S", tr("Enregistrer le projet de carte dans un fichier de votre choix (Ctrl+Maj+S)"))
        act(tr("Dupliquer"), self.action_duplicate, "Ctrl+D", tr("Enregistrer une copie de la carte"))
        tb.addSeparator()
        self.act_undo = act(tr("↶ Annuler"), self.action_undo, "Ctrl+Z", tr("Annuler (Ctrl+Z)"))
        self.act_redo = act(tr("↷ Rétablir"), self.action_redo, "Ctrl+Y", tr("Rétablir (Ctrl+Y)"))
        QShortcut(QKeySequence("Ctrl+Shift+Z"), self, activated=self.action_redo)
        self.act_undo.setEnabled(False)
        self.act_redo.setEnabled(False)
        tb.addSeparator()
        act(tr("Exporter…"), self.action_export, "Ctrl+E", tr("Exporter la carte, le deck ou la planche (Ctrl+E)"), name="primary")
        tb.addSeparator()
        lang_btn = QToolButton()
        lang_btn.setText("🌐 " + tr("Langue"))
        lang_btn.setPopupMode(QToolButton.InstantPopup)
        lang_menu = QMenu(lang_btn)
        cur = self.data.config().get("langue", i18n.current())
        for code, nom in i18n.languages([self.data.root / "LANG", self.data.user / "LANG"]):
            a = lang_menu.addAction(nom)
            a.setCheckable(True)
            a.setChecked(code == cur)
            a.triggered.connect(lambda _=False, code=code: self._set_language(code))
        lang_btn.setMenu(lang_menu)
        tb.addWidget(lang_btn)
        act(tr("Dossiers"), self.action_open_data, None, tr("Ouvrir le dossier USERDATA (vos fichiers)"))
        act(tr("Recharger"), self.action_reload, "F5", tr("Recharger polices, styles et ressources (F5)"))

    def _set_language(self, code):
        try:
            self.data.set_config("langue", code)
            saved = self.data.config().get("langue") == code
        except OSError as e:
            QMessageBox.warning(self, tr("Langue"), str(e))
            return
        if not saved:
            QMessageBox.warning(self, tr("Langue"), str(self.data.user / "config.json"))
            return
        msg = tr("Le changement de langue s'appliquera au prochain lancement.")
        from . import i18n as _i
        f = [d / f"{code}.json" for d in (self.data.root / "LANG", self.data.user / "LANG") if (d / f"{code}.json").exists()]
        if code != "fr" and not any(any(_i._read(x).get("textes", {}).values()) for x in f):
            msg += "\n\n" + tr("Cette langue n'a pas encore de traductions : l'interface restera en français.")
        QMessageBox.information(self, tr("Langue"), msg)

    def _fill_new_menu(self):
        self.new_menu.clear()
        grp = None
        for sid, st in self.data.styles.items():
            if st.get("groupe") != grp:
                grp = st.get("groupe")
                self.new_menu.addSection(tr(grp or ""))
            a = self.new_menu.addAction(dname(st))
            a.triggered.connect(lambda _=False, sid=sid: self.action_new(sid))

    def _build_body(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        split = QSplitter()
        split.setChildrenCollapsible(False)
        outer.addWidget(split, 1)
        self.status = QLabel(tr("Prêt"))
        self.status.setObjectName("status")
        outer.addWidget(self.status)

        # --- galerie
        gal = QWidget()
        gl = QVBoxLayout(gal)
        gl.setContentsMargins(12, 12, 6, 12)
        gl.setSpacing(8)
        title = QLabel(tr("DECK"))
        title.setObjectName("sectionTitle")
        gl.addWidget(title)
        self.cb_project = QComboBox()
        self.cb_project.activated.connect(self._project_chosen)
        b_proj = QToolButton(text="⋯")
        b_proj.setToolTip(tr("Nouveau deck, renommer…"))
        b_proj.clicked.connect(self._project_menu)
        gl.addWidget(_row(self.cb_project, b_proj))
        self.lbl_count = QLabel("")
        self.lbl_count.setObjectName("muted")
        gl.addWidget(self.lbl_count)
        self.search = QLineEdit(placeholderText=tr("Rechercher…"))
        self.search.textChanged.connect(self._filter_gallery)
        gl.addWidget(self.search)
        self.gallery = ReorderList()
        self.gallery.setIconSize(QSize(120, 180))
        self.gallery.setGridSize(QSize(148, 232))
        self.gallery.setResizeMode(QListWidget.Adjust)
        self.gallery.setWordWrap(True)
        self.gallery.setSelectionMode(QAbstractItemView.SingleSelection)
        self.gallery.setContextMenuPolicy(Qt.CustomContextMenu)
        self.gallery.itemClicked.connect(self._gallery_open)
        self.gallery.customContextMenuRequested.connect(self._gallery_menu)
        self.gallery.reordered.connect(self._gallery_reordered)
        gl.addWidget(self.gallery, 1)
        hint = self.gallery_hint = QLabel(tr("Glissez les cartes pour changer l'ordre du deck."))
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        gl.addWidget(hint)
        self.gallery_empty = QLabel(tr("Ce deck est vide.\nCréez une carte puis Ctrl+S."))
        self.gallery_empty.setObjectName("muted")
        self.gallery_empty.setAlignment(Qt.AlignCenter)
        gl.addWidget(self.gallery_empty)
        self.welcome = QWidget()
        wl = QVBoxLayout(self.welcome)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(8)
        self.welcome_lbl = QLabel(tr("Espace de travail vide.\nCréez un deck ou ouvrez le deck exemple."))
        self.welcome_lbl.setObjectName("muted")
        self.welcome_lbl.setAlignment(Qt.AlignCenter)
        self.welcome_lbl.setWordWrap(True)
        wl.addWidget(self.welcome_lbl)
        b_new = QPushButton(tr("Nouveau deck…"))
        b_new.clicked.connect(self._new_deck)
        wl.addWidget(b_new)
        b_ex = QPushButton(tr("Ouvrir le deck exemple"))
        b_ex.clicked.connect(self._open_example)
        wl.addWidget(b_ex)
        gl.addWidget(self.welcome)
        gal.setMinimumWidth(200)
        split.addWidget(gal)

        # --- aperçu
        self.preview = Preview()
        self.preview.selected.connect(self.select)
        self.preview.geometryChanged.connect(self._geometry_from_preview)
        self.preview.wheelScaled.connect(self._wheel_scaled)
        self.preview.nudged.connect(self._nudged)
        self.preview.deleteRequested.connect(self.delete_selected)
        self.preview.editRequested.connect(self._edit_requested)
        self.preview.filesDropped.connect(self._files_dropped)
        split.addWidget(self.preview)

        # --- inspecteur à onglets
        self.tabs = QTabWidget()
        self.tabs.setMinimumWidth(430)
        self.tabs.addTab(self._scrolled(self._build_tab_content), tr("Contenu"))
        self.tabs.addTab(self._scrolled(self._build_tab_style), tr("Style"))
        self.tabs.addTab(self._scrolled(self._build_tab_layers), tr("Calques"))
        self.panels = Panels(self, self._content_layout, self._style_layout)
        split.addWidget(self.tabs)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setStretchFactor(2, 0)
        split.setSizes([250, 700, 520])

    def _scrolled(self, builder):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("root")
        il = QVBoxLayout(inner)
        il.setContentsMargins(6, 12, 12, 12)
        il.setSpacing(12)
        builder(il)
        il.addStretch(1)
        scroll.setWidget(inner)
        return scroll

    # ------------------------------------------------------------------ onglet Contenu
    def _build_tab_content(self, il: QVBoxLayout):
        """Le contenu est généré par les modules du type de carte (voir interface.Panels)."""
        host = QWidget()
        self._content_layout = QVBoxLayout(host)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(12)
        il.addWidget(host)

    # ------------------------------------------------------------------ onglet Style
    def _build_tab_style(self, il: QVBoxLayout):
        s = Section(tr("Style de la carte"))
        self.lbl_style = QLabel("")
        self.lbl_style.setWordWrap(True)
        s.add(self.lbl_style)
        b1 = QPushButton(tr("Appliquer un style…"))
        b1.setObjectName("accent")
        b1.clicked.connect(lambda: self.action_apply_style(False))
        b2 = QPushButton(tr("Réappliquer"))
        b2.setToolTip(tr("Réappliquer le style d'origine de la carte"))
        b2.clicked.connect(lambda: self.action_apply_style(True))
        b3 = QPushButton(tr("Enregistrer comme style…"))
        b3.clicked.connect(self.action_save_style)
        s.add(_row(b1, b2))
        s.add(b3)
        il.addWidget(s)

        host = QWidget()
        self._style_layout = QVBoxLayout(host)
        self._style_layout.setContentsMargins(0, 0, 0, 0)
        self._style_layout.setSpacing(12)
        il.addWidget(host)

    @staticmethod
    def _btn(text, slot):
        b = QPushButton(text)
        b.clicked.connect(slot)
        return b

    # ------------------------------------------------------------------ onglet Calques
    def _build_tab_layers(self, il: QVBoxLayout):
        s = Section(tr("Calques"))
        self.layers = QListWidget()
        self.layers.setMinimumHeight(210)
        self.layers.currentItemChanged.connect(self._layer_clicked)
        s.add(self.layers)
        s.add(_row(self._btn(tr("＋ Image…"), self.add_image_object), self._btn(tr("＋ Encart de texte"), self.add_text_object)))
        self.b_dup = self._btn(tr("Dupliquer"), self.duplicate_selected)
        self.b_del = self._btn(tr("Supprimer"), self.delete_selected)
        self.b_up = self._btn("▲", lambda: self.move_selected(+1))
        self.b_down = self._btn("▼", lambda: self.move_selected(-1))
        self.b_up.setToolTip(tr("Monter (devant les autres objets)"))
        self.b_down.setToolTip(tr("Descendre"))
        s.add(_row(self.b_dup, self.b_del, None, self.b_up, self.b_down))
        il.addWidget(s)

        self.sec_props = Section(tr("Élément sélectionné"))
        s = self.sec_props
        self.lbl_sel = QLabel(tr("Cliquez un élément sur la carte ou dans la liste."))
        self.lbl_sel.setWordWrap(True)
        s.add(self.lbl_sel)
        self.chk_lock = QCheckBox(tr("Verrouillé (empêche tout déplacement par erreur)"))
        self.chk_lock.toggled.connect(self._lock_toggled)
        s.add(self.chk_lock)
        self.sp_x, self.sp_y = _spin(-1500, 2500), _spin(-1500, 2500)
        self.sp_w, self.sp_h = _spin(10, 3000), _spin(10, 3000)
        self.sp_rot = _spin(-180, 180, " °")
        for sp in (self.sp_x, self.sp_y, self.sp_w, self.sp_h, self.sp_rot):
            sp.valueChanged.connect(self._coords_edited)
        s.add(_row(tr("X"), self.sp_x, tr("Y"), self.sp_y))
        s.add(_row(tr("L"), self.sp_w, tr("H"), self.sp_h))
        self.b_rm90 = self._btn("⟲ 90°", lambda: self._rot_by(-90))
        self.b_rp90 = self._btn("⟳ 90°", lambda: self._rot_by(90))
        s.add(_row(tr("Rotation"), self.sp_rot, self.b_rm90, self.b_rp90))
        self.b_reset_pos = self._btn(tr("↺ Remettre à la position du style"), self.reset_position)
        s.add(self.b_reset_pos)
        self.chk_visible = QCheckBox(tr("Visible"))
        self.chk_visible.toggled.connect(self._obj_flags_edited)
        s.add(self.chk_visible)

        # -- objets : options communes
        self.grp_obj = QWidget()
        g = QVBoxLayout(self.grp_obj)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(8)
        self.chk_dessus = QCheckBox(tr("Au-dessus des bandeaux et du texte"))
        self.chk_dessus.toggled.connect(self._obj_flags_edited)
        self.chk_contour = QCheckBox(tr("Le texte contourne cet objet"))
        self.chk_contour.toggled.connect(self._obj_flags_edited)
        self.sp_marge = _spin(0, 120, " px")
        self.sp_marge.valueChanged.connect(self._obj_flags_edited)
        g.addWidget(self.chk_dessus)
        g.addWidget(self.chk_contour)
        g.addWidget(_row(tr("Marge autour"), None, self.sp_marge))
        self.b_change_img = self._btn(tr("Changer d'image…"), self.change_object_image)
        g.addWidget(self.b_change_img)
        s.add(self.grp_obj)

        # -- encart de texte
        self.grp_txt = QWidget()
        g = QVBoxLayout(self.grp_txt)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(8)
        self.o_text = RichEdit(False, False, 90)
        self.o_text.hint.setText(tr("texte de l'encart"))
        self.o_text.changed.connect(self._objtext_edited)
        g.addWidget(self.o_text)
        self.o_font = FontCombo(self.data)
        self.o_font.changed.connect(lambda fam: self._objprop("police", fam))
        g.addWidget(_row(tr("Police"), None, self.o_font))
        self.o_auto = QCheckBox(tr("Taille auto"))
        self.o_auto.toggled.connect(self._objsize_edited)
        self.o_size = _spin(6, 300, " px")
        self.o_size.valueChanged.connect(self._objsize_edited)
        g.addWidget(_row(self.o_auto, None, self.o_size))
        self.o_paint = PeintureButton(self.data)
        self.o_paint.changed.connect(lambda v: self._objprop("couleur", v))
        g.addWidget(_row(tr("Couleur"), None, self.o_paint))
        self.o_align = QComboBox()
        for lab, v in ((tr("Gauche"), "left"), (tr("Centré"), "center"), (tr("Droite"), "right")):
            self.o_align.addItem(lab, v)
        self.o_align.currentIndexChanged.connect(lambda _i: self._objprop("align", self.o_align.currentData()))
        g.addWidget(_row(tr("Alignement"), None, self.o_align))
        self.o_cadre = QCheckBox(tr("Cadre"))
        self.o_cadre.toggled.connect(self._cadre_edited)
        self.o_cadre_col = QPushButton(tr("Couleur…"))
        self.o_cadre_col.clicked.connect(lambda: self._cadre_color("couleur"))
        self.o_cadre_ep = _spin(1, 40, " px")
        self.o_cadre_ep.valueChanged.connect(self._cadre_edited)
        g.addWidget(_row(self.o_cadre, None, self.o_cadre_col, self.o_cadre_ep))
        self.o_fond = QCheckBox(tr("Fond"))
        self.o_fond.toggled.connect(self._cadre_edited)
        self.o_fond_col = QPushButton(tr("Couleur…"))
        self.o_fond_col.clicked.connect(lambda: self._cadre_color("fond"))
        self.o_rayon = _spin(0, 80, " px")
        self.o_rayon.setToolTip(tr("Arrondi des coins"))
        self.o_rayon.valueChanged.connect(self._cadre_edited)
        g.addWidget(_row(self.o_fond, None, self.o_fond_col, self.o_rayon))
        s.add(self.grp_txt)
        il.addWidget(s)
        hint = QLabel(tr("Souris : glisser = déplacer · poignées = taille · poignée ronde = rotation (cran de 15°) · "
                      "molette = taille · flèches = 1 px (Maj = 10 px) · Suppr = supprimer · double-clic = éditer."))
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        il.addWidget(hint)

    def _build_shortcuts(self):
        QShortcut(QKeySequence.Paste, self, activated=self._paste_image)

    # ================================================================== accès modèle
    def apparence(self) -> dict:
        return self.card["apparence"]

    def objs(self) -> list:
        return self.card["objets"]

    def obj(self, oid: str):
        return next((o for o in self.card["objets"] if o["id"] == oid), None)

    def sel_obj(self):
        return self.obj(self.sel[4:]) if self.sel and self.sel.startswith("obj:") else None

    def is_locked(self, key: str) -> bool:
        if key.startswith("obj:"):
            o = self.obj(key[4:])
            return bool(o and o.get("verrou"))
        return self.card["verrous"].get(key, True)

    def locks(self) -> dict:
        d = {k: self.card["verrous"].get(k, True) for k in self.data.calques(self.card.get("type"))}
        for o in self.objs():
            d["obj:" + o["id"]] = bool(o.get("verrou"))
        return d

    def geom_of(self, key: str):
        """(cx, cy, w, h, rot) d'un élément, calculé depuis la carte (None si inexistant)."""
        if key.startswith("obj:"):
            o = self.obj(key[4:])
            if not o:
                return None
            if o["kind"] == "image":
                img = self.data.image(o.get("fichier"))
                s = o.get("echelle", 1.0)
                w, h = (img.width() * s, img.height() * s) if img else (100.0, 100.0)
            else:
                w, h = float(o["l"]), float(o["h"])
            return o["x"], o["y"], w, h, o.get("rot", 0)
        cal = self.data.calques(self.card.get("type")).get(key)
        pl = get_path(self.card, cal["zone"]) if cal else None
        if pl is None:
            return None
        if cal["point"]:                                   # position seule : la taille est celle de l'image
            img = self.data.image(get_path(self.card, cal["image"])) if cal.get("image") else None
            w, h = (img.width(), img.height()) if img else (145, 145)
            return pl[0] + w / 2, pl[1] + h / 2, w, h, 0
        return pl[0] + pl[2] / 2, pl[1] + pl[3] / 2, pl[2], pl[3], 0

    def set_geom(self, key: str, cx, cy, w, h, rot):
        if key.startswith("obj:"):
            o = self.obj(key[4:])
            o["x"], o["y"], o["rot"] = round(cx, 1), round(cy, 1), round(rot, 1)
            if o["kind"] == "image":
                img = self.data.image(o.get("fichier"))
                if img:
                    o["echelle"] = round(max(0.02, w / img.width()), 4)
            else:
                o["l"], o["h"] = round(max(10, w)), round(max(10, h))
        else:
            cal = self.data.calques(self.card.get("type"))[key]
            if cal["point"]:
                set_path(self.card, cal["zone"], [round(cx - w / 2), round(cy - h / 2)])
            else:
                set_path(self.card, cal["zone"], [round(cx - w / 2), round(cy - h / 2), round(w), round(h)])

    # ================================================================== état <-> interface
    def sync_ui(self):
        """Recharge tous les widgets depuis self.card (les panneaux sont reconstruits si le type de carte change)."""
        self._loading = True
        if self.panels.type_id != self.card.get("type"):
            self.panels.rebuild(self.card.get("type"))
        self.panels.load(self.card)
        self._loading = False
        self._update_style_label()
        self.refresh_layers()
        self.refresh_props()
        self._update_title()

    def _update_style_label(self):
        so = self.card.get("style_origine") or {}
        n = sum(len(v) for v in self.data.style_diff(self.card, so.get("id")).values())
        self.lbl_style.setText(tr("Style d'origine : <b>{nom}</b>", nom=dname(self.data.styles.get(so.get("id"), {"nom": so.get("nom", "—")})))
                               + (tr("<br><span style='color:#f0a25a'>{n} élément(s) modifié(s) depuis ce style</span>", n=n) if n else
                                  tr("<br><span style='color:#8d8576'>Identique au style</span>")))

    def mark_dirty(self):
        if not self.dirty:
            self.dirty = True
        self._update_title()

    def _update_title(self):
        name = self.path.stem if self.path else tr("nouvelle carte")
        self.setWindowTitle(tr("{mark}{name} — Warhammer Quest 1995 · Éditeur de cartes", mark="● " if self.dirty else "", name=name))

    # ================================================================== édition : contenu



    def _mentions_menu(self, edit, btn):
        m = QMenu(self)
        for cat in self.data.mention_cats:
            sub = m.addMenu(dname(cat))
            if not cat["mentions"]:
                sub.addAction(tr("(vide)")).setEnabled(False)
            for t in cat["mentions"]:
                a = sub.addAction(t.replace("\n", " ↵ ") + ("   ★" if t in cat.get("perso", []) else ""))
                a.triggered.connect(lambda _=False, t=t: edit.setPlainText(t))
        m.addSeparator()
        a_save = m.addAction(tr("Enregistrer cette mention…"))
        r = m.exec(btn.mapToGlobal(btn.rect().bottomLeft()))
        if r == a_save:
            self._save_mention(edit)

    def _save_mention(self, edit):
        txt = edit.toPlainText().strip()
        if not txt:
            self._flash(tr("Le texte du bas est vide"), warn=True)
            return
        names = [dname(c) for c in self.data.mention_cats] + [tr("＋ Nouvelle catégorie…")]
        name, ok = QInputDialog.getItem(self, tr("Enregistrer la mention"), tr("Catégorie :"), names, 0, False)
        if not ok:
            return
        if name.startswith("＋"):
            n, ok = QInputDialog.getText(self, tr("Nouvelle catégorie"), tr("Nom de la catégorie :"))
            if not ok or not n.strip():
                return
            cid = self.data.new_mention_cat(n.strip())
        else:
            cid = next(c["id"] for c in self.data.mention_cats if dname(c) == name)
        self.data.save_mention(cid, txt)
        self._flash(tr("Mention enregistrée dans « {cat} »", cat=name if not name.startswith("＋") else n))

    # ================================================================== édition : style







    def action_apply_style(self, reapply: bool):
        so = self.card.get("style_origine") or {}
        if reapply and so.get("id") not in self.data.styles:
            self._flash(tr("Le style d'origine n'existe plus"), warn=True)
            return
        dlg = ApplyStyleDialog(self.data, self.card, so.get("id") if reapply else None, self)
        if dlg.exec():
            sid, cats, reset = dlg.result_values()
            if dlg.changes_type():
                self.data.convert_card(self.card, sid, cats, reset)
                self.commit()
                self.sync_ui()
                self._flash(tr("Style « {nom} » appliqué", nom=dname(self.data.styles[sid])))
                return
            if not cats:
                return
            self.data.apply_style(self.card, sid, cats, reset)
            self.commit()
            self.sync_ui()
            self._flash(tr("Style « {nom} » appliqué", nom=dname(self.data.styles[sid])))

    def action_save_style(self):
        name, ok = QInputDialog.getText(self, tr("Enregistrer comme style"), tr("Nom du style :"),
                                        text=(self.card.get("style_origine") or {}).get("nom", "") + " (perso)")
        if not ok or not name.strip():
            return
        from .core import slugify as _slug
        if _slug(name) in self.data.styles and QMessageBox.question(
                self, tr("Style existant"), tr("Un style porte déjà ce nom. Le remplacer par votre version ?")) != QMessageBox.Yes:
            return
        self.data.save_style(self.card, name.strip())
        self.commit()
        self._update_style_label()
        self._flash(tr("Style « {nom} » enregistré dans USERDATA/STYLES", nom=name.strip()))

    # ================================================================== sélection / calques
    def select(self, key, rebuild_layers=True):
        self.sel = key
        self.preview.sel = key
        self.preview.update()
        if rebuild_layers:
            self.refresh_layers()
        self.refresh_props()

    def _calque_nom(self, key: str) -> str:
        cal = self.data.calques(self.card.get("type")).get(key)
        return cal["nom"] if cal else key

    def refresh_layers(self):
        self.layers.blockSignals(True)
        self.layers.clear()
        lock = lambda k: "🔒 " if self.is_locked(k) else "    "
        for o in reversed(self.objs()):
            k = "obj:" + o["id"]
            ico = "🖼" if o["kind"] == "image" else "🅣"
            it = QListWidgetItem(f"{lock(k)}{ico}  {o.get('nom') or o['id']}" + ("" if o.get("visible", True) else tr("   (masqué)")))
            it.setData(Qt.UserRole, k)
            self.layers.addItem(it)
        for k, cal in self.data.calques(self.card.get("type")).items():
            if not self.data.calque_visible(self.card, k):
                continue
            it = QListWidgetItem(f"{lock(k)}▭  {tr(cal['nom'])}")
            it.setData(Qt.UserRole, k)
            self.layers.addItem(it)
        for i in range(self.layers.count()):
            if self.layers.item(i).data(Qt.UserRole) == self.sel:
                self.layers.setCurrentRow(i)
        self.layers.blockSignals(False)

    def _layer_clicked(self, cur, _prev):
        if cur is not None and cur.data(Qt.UserRole) != self.sel:
            self.select(cur.data(Qt.UserRole), rebuild_layers=False)

    def _edit_requested(self, key):
        self.tabs.setCurrentIndex(2 if key.startswith("obj:") else 0)

    def refresh_props(self):
        self._pl = True
        key = self.sel
        g = self.geom_of(key) if key else None
        self.sec_props.setEnabled(g is not None)
        if g is None:
            self.sel = None
            self.lbl_sel.setText(tr("Cliquez un élément sur la carte ou dans la liste."))
            for w in (self.grp_obj, self.grp_txt, self.chk_visible, self.b_reset_pos):
                w.setVisible(False)
            self._pl = False
            for b in (self.b_dup, self.b_del, self.b_up, self.b_down):
                b.setEnabled(False)
            return
        cx, cy, w, h, rot = g
        o = self.sel_obj()
        locked = self.is_locked(key)
        self.lbl_sel.setText(f"<b>{o.get('nom') or o['id']}</b>" if o else f"<b>{tr(self._calque_nom(key))}</b>")
        self.chk_lock.setChecked(locked)
        for sp, v in ((self.sp_x, cx - w / 2), (self.sp_y, cy - h / 2), (self.sp_w, w), (self.sp_h, h), (self.sp_rot, rot)):
            sp.blockSignals(True)
            sp.setValue(round(v))
            sp.blockSignals(False)
            sp.setEnabled(not locked)
        is_img = bool(o and o["kind"] == "image")
        fixed = bool(not o and not self.data.calques(self.card.get("type")).get(key, {}).get("redimensionnable", True))
        self.sp_h.setEnabled(not locked and not is_img and not fixed)
        self.sp_w.setEnabled(not locked and not fixed)
        self.sp_rot.setEnabled(not locked and o is not None)
        self.b_rm90.setEnabled(not locked and o is not None)
        self.b_rp90.setEnabled(not locked and o is not None)
        self.b_reset_pos.setVisible(o is None)
        self.chk_visible.setVisible(o is not None)
        self.grp_obj.setVisible(o is not None)
        self.grp_txt.setVisible(bool(o and o["kind"] == "texte"))
        self.b_change_img.setVisible(is_img)
        for b in (self.b_dup, self.b_del):
            b.setEnabled(o is not None)
        self.b_up.setEnabled(o is not None)
        self.b_down.setEnabled(o is not None)
        if o:
            self.chk_visible.setChecked(o.get("visible", True))
            self.chk_dessus.setChecked(o.get("dessus", o["kind"] == "texte"))
            self.chk_contour.setChecked(o.get("contour", False))
            self.sp_marge.setValue(int(o.get("marge", 16)))
            if o["kind"] == "texte":
                self.o_text.set_markup(o.get("markup", ""))
                self.o_font.set_family(o.get("police", "Garamond"))
                self.o_auto.setChecked(not o.get("taille"))
                self.o_size.setEnabled(bool(o.get("taille")))
                self.o_size.setValue(int(o.get("taille") or 40))
                self.o_paint.set_value(o.get("couleur"))
                self.o_align.setCurrentIndex(max(0, self.o_align.findData(o.get("align", "center"))))
                cad = o.get("cadre") or {}
                self.o_cadre.setChecked(bool(cad.get("actif")))
                self.o_cadre_ep.setValue(int(cad.get("epaisseur", 3)))
                self.o_fond.setChecked(bool(cad.get("fond")))
                self.o_rayon.setValue(int(cad.get("rayon", 0)))
        self._pl = False

    # ------------------------------------------------------------------ propriétés
    def _lock_toggled(self, on):
        if self._pl or not self.sel:
            return
        o = self.sel_obj()
        if o:
            o["verrou"] = on
        else:
            self.card["verrous"][self.sel] = on
        self.commit()
        self.refresh_layers()
        self.refresh_props()
        self.preview.locks = self.locks()
        self.preview.update()

    def _coords_edited(self, *_):
        if self._pl or not self.sel or self.is_locked(self.sel):
            return
        g = self.geom_of(self.sel)
        if not g:
            return
        o = self.sel_obj()
        w, h = self.sp_w.value(), self.sp_h.value()
        if not o and not self.data.calques(self.card.get("type")).get(self.sel, {}).get("redimensionnable", True):
            w, h = g[2], g[3]
        if o and o["kind"] == "image":
            ratio = g[3] / g[2] if g[2] else 1
            h = w * ratio
        self.set_geom(self.sel, self.sp_x.value() + w / 2, self.sp_y.value() + h / 2, w, h, self.sp_rot.value())
        self.commit("coords:" + self.sel)
        self.refresh_props()

    def _rot_by(self, d):
        o = self.sel_obj()
        if not o or o.get("verrou"):
            return
        r = (o.get("rot", 0) + d + 180) % 360 - 180
        o["rot"] = r
        self.commit()
        self.refresh_props()

    def reset_position(self):
        key = self.sel
        if not key or key.startswith("obj:"):
            return
        snap = ((self.card.get("style_origine") or {}).get("snapshot") or {}).get("apparence", {}).get("placement", {})
        if key in snap:
            self.apparence()["placement"][key] = list(snap[key])
            self.commit()
            self.refresh_props()
            self._flash(tr("Position du style rétablie"))

    def _obj_flags_edited(self, *_):
        o = self.sel_obj()
        if self._pl or not o:
            return
        o["visible"] = self.chk_visible.isChecked()
        o["dessus"] = self.chk_dessus.isChecked()
        o["contour"] = self.chk_contour.isChecked()
        o["marge"] = self.sp_marge.value()
        self.commit("flags")
        self.refresh_layers()

    def _objprop(self, k, v):
        o = self.sel_obj()
        if self._pl or not o:
            return
        o[k] = v
        self.commit("op:" + k)

    def _objtext_edited(self):
        o = self.sel_obj()
        if self._pl or not o:
            return
        o["markup"] = self.o_text.markup()
        first = strip_markup(o["markup"]).strip().split("\n")[0][:24]
        if o.get("nom", "").startswith(("Texte", "Encart", tr("Texte"), tr("Encart"))) or not o.get("nom"):
            o["nom"] = first or tr("Encart de texte")
        self.commit("objtext")
        self.refresh_layers()

    def _objsize_edited(self, *_):
        o = self.sel_obj()
        if self._pl or not o:
            return
        self.o_size.setEnabled(not self.o_auto.isChecked())
        o["taille"] = None if self.o_auto.isChecked() else self.o_size.value()
        self.commit("objsize")

    def _cadre_edited(self, *_):
        o = self.sel_obj()
        if self._pl or not o:
            return
        cad = o.setdefault("cadre", {})
        cad["actif"] = self.o_cadre.isChecked()
        cad["epaisseur"] = self.o_cadre_ep.value()
        cad["rayon"] = self.o_rayon.value()
        if self.o_fond.isChecked():
            cad["fond"] = cad.get("fond") or "#ffffffff"
        else:
            cad["fond"] = None
        self.commit("cadre")

    def _cadre_color(self, which):
        o = self.sel_obj()
        if not o:
            return
        cad = o.setdefault("cadre", {})
        cur = QColor(cad.get("couleur", "#000000") if which == "couleur" else (cad.get("fond") or "#ffffffff"))
        c = QColorDialog.getColor(cur, self, tr("Couleur"), QColorDialog.ShowAlphaChannel)
        if c.isValid():
            cad[which] = c.name() if which == "couleur" else c.name(QColor.HexArgb)
            if which == "fond":
                self.o_fond.setChecked(True)
            self.commit()

    # ------------------------------------------------------------------ objets
    def add_image_object(self):
        dlg = LibraryDialog(self.data, "ILLUSTRATIONS", tr("Bibliothèque d'images"), self)
        if dlg.exec() and dlg.selected:
            self._add_image(dlg.selected)

    def _add_image(self, rel):
        if self.data.image(rel) is None:
            self._flash(tr("Image illisible : {rel}", rel=rel), warn=True)
            return
        o = self.data.make_image_object(self.card, rel)
        self.objs().append(o)
        self.commit()
        self.select("obj:" + o["id"])
        self.tabs.setCurrentIndex(2)

    def change_object_image(self):
        o = self.sel_obj()
        if not o or o["kind"] != "image":
            return
        dlg = LibraryDialog(self.data, "ILLUSTRATIONS", tr("Changer l'image"), self)
        if dlg.exec() and dlg.selected:
            img = self.data.image(dlg.selected)
            if img:
                o["fichier"] = dlg.selected
                o["nom"] = Path(dlg.selected).stem
                self.commit()
                self.refresh_layers()
                self.refresh_props()

    def add_text_object(self):
        o = self.data.make_text_object(self.card)
        self.objs().append(o)
        self.commit()
        self.select("obj:" + o["id"])
        self.tabs.setCurrentIndex(2)
        self.o_text.edit.setFocus()
        self.o_text.edit.selectAll()

    def duplicate_selected(self):
        o = self.sel_obj()
        if not o:
            return
        n = copy.deepcopy(o)
        n["id"] = self.data.new_object_id(self.card)
        n["x"], n["y"] = o["x"] + 24, o["y"] + 24
        n["verrou"] = False
        self.objs().append(n)
        self.commit()
        self.select("obj:" + n["id"])

    def delete_selected(self):
        o = self.sel_obj()
        if not o:
            return
        self.objs().remove(o)
        self.commit()
        self.select(None)

    def move_selected(self, d):
        o = self.sel_obj()
        if not o:
            return
        L = self.objs()
        i = L.index(o)
        j = i + d
        if 0 <= j < len(L):
            L[i], L[j] = L[j], L[i]
            self.commit()
            self.refresh_layers()

    # ------------------------------------------------------------------ souris / clavier (aperçu)
    def _geometry_from_preview(self, key, g, final):
        if self.is_locked(key) or not self.geom_of(key):
            return
        h = g["h"]
        cal = self.data.calques(self.card.get("type")).get(key)
        if cal and not cal["point"] and self.report:       # la zone affichée peut dépasser la zone enregistrée (extension)
            it = next((i for i in self.report.items if i["key"] == key), None)
            pl = get_path(self.card, cal["zone"])
            if it and pl:
                h = g["h"] - (it["h"] - pl[3])
                g = dict(g, cy=g["cy"] - (it["h"] - pl[3]) / 2 + 0)
        self.set_geom(key, g["cx"], g["cy"], g["w"], h, g["rot"])
        self.commit("drag:" + key)
        self.refresh_props()

    def _wheel_scaled(self, key, k):
        if self.is_locked(key) or not self.geom_of(key):
            return
        cx, cy, w, h, rot = self.geom_of(key)
        self.set_geom(key, cx, cy, w * k, h * k, rot)
        self.commit("wheel:" + key)
        self.refresh_props()

    def _nudged(self, dx, dy):
        key = self.sel
        if not key or self.is_locked(key) or not self.geom_of(key):
            return
        cx, cy, w, h, rot = self.geom_of(key)
        self.set_geom(key, cx + dx, cy + dy, w, h, rot)
        self.commit("nudge:" + key)
        self.refresh_props()

    # ------------------------------------------------------------------ fichiers déposés / collés
    def _files_dropped(self, files):
        for f in files:
            ext = Path(f).suffix.lower()
            if ext in (".png", ".webp", ".jpg", ".jpeg", ".bmp"):
                self._add_image(self.data.import_image(f))
            elif ext == CARD_EXT and self.maybe_save():
                self.open_path(Path(f))
                return

    def _paste_image(self):
        w = QApplication.focusWidget()
        if isinstance(w, (QLineEdit, QPlainTextEdit)) or (w and w.parent() and isinstance(w.parent(), RichEdit)):
            if hasattr(w, "paste"):
                w.paste()
            return
        img = QApplication.clipboard().image()
        if not img.isNull():
            self._add_image(self.data.import_qimage(img, "collage"))
            self._flash(tr("Image collée dans USERDATA/ILLUSTRATIONS"))

    # ================================================================== rendu
    def schedule_render(self):
        self.render_timer.start()

    def _do_render(self):
        img, rep = render_card(self.card, self.data, with_report=True)
        self.report = rep
        self.preview.set_state(img, rep.items, self.sel, self.locks())
        # tailles automatiques affichées dans les compteurs
        self._loading = True
        self.panels.show_sizes(rep.sizes)
        self._loading = False
        self._update_style_label()
        if rep.warnings:
            self._flash("⚠  " + " · ".join(rep.warnings), warn=True)
        else:
            lab = (("titre", N_("Titre")), ("lore", N_("Ambiance")), ("regles", N_("Règles")), ("bas", N_("Bas")))
            parts = [f"{tr(name)} {rep.sizes[k]} px" for k, name in lab if k in rep.sizes]
            self._flash("  ·  ".join(parts) + "      —  " + (tr("modifié") if self.dirty else tr("enregistré")))

    def _flash(self, msg: str, warn=False):
        self.status.setText(msg)
        self.status.setStyleSheet("color:#f0a25a;" if warn else "")

    # ================================================================== galerie
    def refresh_gallery(self):
        self.cb_project.blockSignals(True)
        self.cb_project.clear()
        for slug, nom in self.data.projects():
            self.cb_project.addItem(nom, slug)
        if self.data.project is None:
            self.cb_project.addItem(tr("(aucun deck)"), None)
        self.cb_project.setCurrentIndex(max(0, self.cb_project.findData(self._cur_slug())))
        self.cb_project.blockSignals(False)
        self.gallery.clear()
        self._thumb_queue = []
        for p in self.data.card_files():
            try:
                title = strip_markup(self.data.load_card(p)["textes"].get("titre", "")).replace("\n", " ")
            except Exception:
                title = p.stem
            it = QListWidgetItem(f"{self.gallery.count() + 1}. {title or p.stem}")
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
                it.setSelected(True)
        if self._thumb_queue:
            self.thumb_timer.start()
        self._filter_gallery(self.search.text())
        none = self.data.project is None
        self.welcome.setVisible(none)
        self.gallery_hint.setVisible(not none)
        self.gallery_empty.setVisible(not none and self.gallery.count() == 0)
        self.search.setEnabled(not none)
        self._update_count()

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

    def _project_chosen(self, i):
        slug = self.cb_project.itemData(i)
        if slug is None or slug == self._cur_slug() or not self.maybe_save():
            self.cb_project.setCurrentIndex(max(0, self.cb_project.findData(self._cur_slug())))
            return
        self.data.open_project(slug)
        self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
        self.refresh_gallery()

    def _project_menu(self):
        m = QMenu(self)
        a_new = m.addAction(tr("Nouveau deck…"))
        a_ren = m.addAction(tr("Renommer ce deck…"))
        a_ren.setEnabled(self.data.project is not None)
        m.addSeparator()
        a_ex = m.addAction(tr("Ouvrir le deck exemple"))
        a_ex.setEnabled(bool(self.data.examples()))
        r = m.exec(self.cb_project.mapToGlobal(self.cb_project.rect().bottomLeft()))
        if r == a_new:
            self._new_deck()
        elif r == a_ex:
            self._open_example()
        elif r == a_ren:
            n, ok = QInputDialog.getText(self, tr("Renommer le deck"), tr("Nom du deck :"), text=self.data.deck()["nom"])
            if ok and n.strip():
                self.data.rename_project(n.strip())
                self.refresh_gallery()

    def _switch_project(self, slug: str):
        self.data.open_project(slug)
        self._load_into_ui(self.data.new_card((self.card.get("style_origine") or {}).get("id")), None)
        self.refresh_gallery()

    def _new_deck(self, *_):
        n, ok = QInputDialog.getText(self, tr("Nouveau deck"), tr("Nom du deck :"))
        if ok and n.strip() and self.maybe_save():
            self._switch_project(self.data.create_project(n.strip()).name)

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
        if self.maybe_save():
            self._switch_project(self.data.install_example(slug))

    def _ensure_project(self) -> bool:
        """Un deck est nécessaire pour enregistrer : on propose d'en créer un."""
        if self.data.project is not None:
            return True
        n, ok = QInputDialog.getText(self, tr("Nouveau deck"), tr("Nom du deck :"), text=tr("Mon deck"))
        if not ok or not n.strip():
            return False
        self.data.open_project(self.data.create_project(n.strip()).name)
        self.refresh_gallery()
        return True

    def _thumb_step(self):
        if not self._thumb_queue:
            self.thumb_timer.stop()
            return
        p = self._thumb_queue.pop(0)
        try:
            card = self.data.load_card(p)
            img = render_card(card, self.data, scale=0.2)
            icon = QIcon(QPixmap.fromImage(img))
            self._thumbs[(str(p), p.stat().st_mtime_ns)] = icon
            for i in range(self.gallery.count()):
                it = self.gallery.item(i)
                if it.data(Qt.UserRole) == str(p):
                    it.setIcon(icon)
                    break
        except Exception:
            pass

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
        if not it:
            return
        p = Path(it.data(Qt.UserRole))
        m = QMenu(self)
        a_open = m.addAction(tr("Ouvrir"))
        a_dup = m.addAction(tr("Dupliquer"))
        a_png = m.addAction(tr("Exporter…"))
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
        if r == a_open:
            self._gallery_open(it)
        elif r == a_dup:
            card = self.data.load_card(p)
            card["textes"]["titre"] = card["textes"]["titre"] + " (copie)"
            self.data.save_card(card, self._unique_path(slugify(card["textes"]["titre"])))
            self.refresh_gallery()
        elif r == a_png:
            self.action_export(self.data.load_card(p), p.stem)
        elif r == a_del:
            if QMessageBox.question(self, tr("Supprimer"), tr("Supprimer définitivement « {t} » ?", t=it.data(Qt.UserRole + 1))) == QMessageBox.Yes:
                p.unlink(missing_ok=True)
                if self.path and p.resolve() == self.path.resolve():
                    self.path = None
                    self.dirty = True
                    self._update_title()
                self.refresh_gallery()

    # ================================================================== fichiers
    def _unique_path(self, slug: str) -> Path:
        base = self.data.project
        p = base / f"{slug}{CARD_EXT}"
        n = 2
        while p.exists():
            p = base / f"{slug}_{n}{CARD_EXT}"
            n += 1
        return p

    def maybe_save(self) -> bool:
        if not self.dirty:
            return True
        r = QMessageBox.question(self, tr("Modifications non enregistrées"),
                                 tr("Enregistrer la carte en cours avant de continuer ?"),
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Cancel:
            return False
        if r == QMessageBox.Save:
            return bool(self.action_save())
        return True

    def _load_into_ui(self, card, path):
        self.card = card
        self.path = path
        self.dirty = False
        self.sel = None
        self.preview.sel = None
        self._hist_reset()
        self._update_undo_actions()
        self.sync_ui()
        self.schedule_render()

    def open_path(self, p: Path):
        try:
            card = self.data.load_card(p)
        except Exception as exc:
            QMessageBox.warning(self, tr("Ouverture impossible"), str(exc))
            return
        self._load_into_ui(card, p)
        self.refresh_gallery()

    def action_new(self, style_id=None):
        if not self.maybe_save():
            return
        sid = style_id or (self.card.get("style_origine") or {}).get("id")
        self._load_into_ui(self.data.new_card(sid), None)
        self.gallery.clearSelection()

    def action_save(self):
        if not self._ensure_project():
            return False
        if self.path is None:
            self.path = self._unique_path(slugify(self.card["textes"].get("titre", "")))
        self.data.save_card(self.card, self.path)
        self.dirty = False
        self._update_title()
        self.refresh_gallery()
        self._flash(tr("Enregistré : {deck} / {f}", deck=self.data.deck()["nom"], f=self.path.name))
        return True

    def action_open_file(self):
        """Ouvre un fichier .wqcard : si son dossier est un deck de PROJETS, ce deck est ouvert avec."""
        if not self.maybe_save():
            return
        base = self.data.project or (self.data.user / "PROJETS")
        f, _ = QFileDialog.getOpenFileName(self, tr("Ouvrir un projet de carte"), str(base),
                                           tr("Projet de carte") + f" (*{CARD_EXT})")
        if not f:
            return
        p = Path(f)
        projets = (self.data.user / "PROJETS").resolve()
        if p.resolve().parent.parent == projets and p.parent.resolve() != (self.data.project or Path()).resolve():
            self.data.open_project(p.parent.name)
        self.open_path(p)
        self.refresh_gallery()

    def action_save_as(self):
        """Enregistre la carte sous le nom et à l'endroit choisis (ce fichier devient la carte courante)."""
        start = self.path or ((self.data.project or (self.data.user / "PROJETS")) /
                              (slugify(self.card["textes"].get("titre", "")) + CARD_EXT))
        f, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer sous"), str(start),
                                           tr("Projet de carte") + f" (*{CARD_EXT})")
        if not f:
            return False
        p = Path(f)
        if p.suffix != CARD_EXT:
            p = p.with_suffix(CARD_EXT)
        self.data.save_card(self.card, p)
        self.path = p
        self.dirty = False
        self._update_title()
        self.refresh_gallery()
        self._flash(tr("Enregistré : {deck} / {f}", deck=p.parent.name, f=p.name))
        return True

    def action_duplicate(self):
        if not self._ensure_project():
            return
        card = copy.deepcopy(self.card)
        card["textes"]["titre"] += " (copie)"
        p = self._unique_path(slugify(card["textes"]["titre"]))
        self.data.save_card(card, p)
        if self.maybe_save():
            self.open_path(p)

    def action_export(self, card=None, stem=None):
        card = card if isinstance(card, dict) else self.card
        if stem is None:
            stem = self.path.stem if self.path else strip_markup(self.card["textes"].get("titre", "")) or "carte"
        if self.dirty and QMessageBox.question(self, tr("Exporter"), tr("Enregistrer la carte en cours avant d'exporter ?"),
                                               QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            self.action_save()
        ExportDialog(self.data, self.data.card_files(), card, stem, self).exec()
        self._update_count()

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
        if self.maybe_save():
            e.accept()
        else:
            e.ignore()
