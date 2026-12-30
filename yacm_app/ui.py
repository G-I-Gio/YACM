"""Fenêtre principale de l'éditeur : thème Qt et assemblage des morceaux de `yacm_app/fenetre/`."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPen, QColor, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import QApplication, QMainWindow, QWidget

from yacm_engine.i18n import tr
from .geometrie import MemoireGeometrie, restaurer
from .workspace import Workspace
from .widgets import GardeMolette, RichEdit
from .diagnostic import perf
from .fenetre import (HistoriqueMixin, ConstructionMixin, PanneauxMixin, LiaisonsMixin, ArcMixin, EtatMixin, AlignementMixin, AideEditionMixin, CalquesMixin, ObjetsMixin, RenduMixin,
                      GalerieMixin, SessionsUiMixin, ProjetsUiMixin, FichiersUiMixin, DiagnosticMixin, PacksUiMixin, EditeurTypeMixin,
                      SeriesUiMixin, ImportUiMixin, ExtensionsMenuMixin)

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
QPushButton#statusBtn { background: #35312d; border: 1px solid #4a453f; border-radius: 6px; padding: 3px 12px; margin: 3px 0; }
QPushButton#statusBtn:hover { background: #413c37; border-color: #6a6258; }
QPushButton::menu-indicator { subcontrol-position: right center; subcontrol-origin: padding; right: 8px; }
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
QTabWidget::pane { border: 1px solid #3a3632; border-radius: 0 6px 6px 6px; top: -1px; background: #232120; }
QTabWidget QScrollArea { border: none; background: #232120; }
QTabBar::tab { background: #1a1918; color: #b9b0a0; padding: 8px 18px; border: 1px solid #3a3632; border-bottom: none;
               border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 2px; margin-top: 3px; }
QTabBar::tab:selected { background: #232120; color: #c9a24b; margin-top: 0; padding-bottom: 9px; margin-bottom: -1px; }
QTabBar::tab:hover:!selected { background: #2b2826; }
QToolButton#chip { background: #35312d; border: 1px solid #4a453f; border-radius: 14px; min-width: 28px; min-height: 28px; font-weight: 700; }
QToolButton#chip:checked { background: #c9a24b; color: #1a1612; border-color: #c9a24b; }
QToolButton#chip:disabled { color: #6f685c; }
"""


_log = logging.getLogger("yacm")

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
    if not hasattr(app, "_garde_molette"):
        app._garde_molette = GardeMolette(app)
        app.installEventFilter(app._garde_molette)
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
    up, down = _arrow_icons(Path(cache_dir) if cache_dir else Path.home() / ".yacm_cache")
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


class MainWindow(HistoriqueMixin, ConstructionMixin, PanneauxMixin, LiaisonsMixin, ArcMixin, EtatMixin, AlignementMixin, AideEditionMixin, CalquesMixin, ObjetsMixin, RenduMixin, GalerieMixin, SessionsUiMixin, ProjetsUiMixin, FichiersUiMixin, DiagnosticMixin, PacksUiMixin, EditeurTypeMixin, SeriesUiMixin, ImportUiMixin, ExtensionsMenuMixin, QMainWindow):
    """Fenêtre principale : assemble les mixins de `yacm_app/fenetre/` ; ne garde que la construction et les constantes."""
    _lowres = False          # vrai pendant un glissement à la souris : aperçu rendu à demi-résolution
    _hist_stale = False
    def __init__(self, data: Workspace):
        super().__init__()
        perf.jalon("construction de la fenêtre principale")
        self.data = data
        data.apres_ouverture_projet = self._conflits_palettes
        data.sur_propagation = self._propagation_palettes
        RichEdit.regler_marques(bool(data.config().get("marques_texte", False)))       # ¶ : tabulations et espaces visibles dans les éditeurs de texte
        RichEdit.sur_marques = lambda on: data.set_config("marques_texte", bool(on))
        self.card = data.new_card()
        self.path: Path | None = None
        self.editeur: dict | None = None            # mode éditeur de type (voir action_editeur_demarrer)
        self.dirty = False
        self._loading = False
        self._pl = False                      # chargement du panneau de propriétés
        self.sel: str | None = None
        self._thumbs: dict[tuple, QIcon] = {}
        self._thumb_queue: list[Path] = []
        self.report = None
        self._ouverture = None                      # carte telle qu'à l'ouverture (voir etat_de_reference)
        self.setWindowTitle(tr("YACM — Yet Another Card Maker"))
        self.resize(1560, 940)
        restaurer(self, data, "principale")                                    # taille et position de la dernière fois (voir geometrie.py)
        QApplication.instance().installEventFilter(MemoireGeometrie(data, self))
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
        QTimer.singleShot(0, self._startup_code_check)
        self.secours_timer = QTimer(self, interval=self.INTERVALLE_SECOURS)
        self.secours_timer.timeout.connect(self.sauvegarde_secours)
        self.secours_timer.start()
        QTimer.singleShot(0, self._proposer_recuperation)

    INTERVALLE_SECOURS = 30000          # ms entre deux sauvegardes de secours de la carte modifiée
