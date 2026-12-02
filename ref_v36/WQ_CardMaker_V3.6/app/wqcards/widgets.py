"""Widgets sur mesure : éditeur de texte riche (gras/italique), aperçu interactif, sections."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (QColor, QCursor, QFont, QImage, QKeySequence, QPainter, QPen, QShortcut,
                           QTextCharFormat, QTextCursor, QTextFormat)
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QSpinBox, QTextEdit, QToolButton, QVBoxLayout, QWidget)

from .i18n import dname, tr
from .render import parse_markup

GOLD = "#c9a24b"


def _spin(lo, hi, suffix="", w=84):
    s = QSpinBox()
    s.setRange(lo, hi)
    if suffix:
        s.setSuffix(suffix)
    s.setMinimumWidth(w)
    s.setKeyboardTracking(False)
    return s


def _row(*widgets, stretch_after=None):
    w = QWidget()
    r = QHBoxLayout(w)
    r.setContentsMargins(0, 0, 0, 0)
    r.setSpacing(6)
    for x in widgets:
        if x is None:
            r.addStretch(1)
        elif isinstance(x, str):
            l = QLabel(x)
            l.setObjectName("fieldLabel")
            r.addWidget(l)
        else:
            r.addWidget(x)
    return w


# ----------------------------------------------------------------------------- texte riche
class RichEdit(QWidget):
    """Zone de texte avec boutons Gras / Italique. Stocke le style sous forme de balises <b> <i>
    (inversion par rapport au style de base du bloc : lore = gras italique, règles = gras)."""

    changed = Signal()

    def __init__(self, base_bold: bool, base_italic: bool, height: int = 110, parent=None):
        super().__init__(parent)
        self.base_b, self.base_i = base_bold, base_italic
        self._loading = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        bar = QHBoxLayout()
        bar.setSpacing(4)
        self.btn_b = QToolButton(text=tr("G"))
        self.btn_i = QToolButton(text=tr("I"))
        self.btn_u = QToolButton(text=tr("S"))
        for b, tip, key in ((self.btn_b, tr("Gras (Ctrl+B)"), "Ctrl+B"), (self.btn_i, tr("Italique (Ctrl+I)"), "Ctrl+I"),
                            (self.btn_u, tr("Souligné (Ctrl+U)"), "Ctrl+U")):
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setFixedSize(30, 26)
            b.setObjectName("fmtButton")
            bar.addWidget(b)
        self.btn_b.setStyleSheet("font-weight:bold;")
        self.btn_i.setStyleSheet("font-style:italic;")
        self.btn_u.setStyleSheet("text-decoration:underline;")
        bar.addStretch(1)
        self.hint = QLabel("")
        self.hint.setObjectName("muted")
        bar.addWidget(self.hint)
        lay.addLayout(bar)

        self.edit = QTextEdit()
        self.edit.setAcceptRichText(False)
        self.edit.setMinimumHeight(height)
        self.edit.setTabChangesFocus(True)
        self.edit.setStyleSheet(
            "QTextEdit { font-family: 'Garamond'; font-size: 21px; "
            f"font-weight: {'bold' if base_bold else 'normal'}; font-style: {'italic' if base_italic else 'normal'}; }}")
        lay.addWidget(self.edit)

        self.btn_b.clicked.connect(lambda: self._toggle("b"))
        self.btn_i.clicked.connect(lambda: self._toggle("i"))
        self.btn_u.clicked.connect(lambda: self._toggle("u"))
        QShortcut(QKeySequence("Ctrl+B"), self.edit, lambda: self._toggle("b", from_key=True))
        QShortcut(QKeySequence("Ctrl+I"), self.edit, lambda: self._toggle("i", from_key=True))
        QShortcut(QKeySequence("Ctrl+U"), self.edit, lambda: self._toggle("u", from_key=True))
        self.edit.textChanged.connect(self._on_text)
        self.edit.cursorPositionChanged.connect(self._sync_buttons)
        self.edit.currentCharFormatChanged.connect(lambda _f: self._sync_buttons())

    def set_base(self, bold: bool, italic: bool):
        """Style de base du bloc (selon le type de carte) : les balises ne notent que l'écart avec lui."""
        self.base_b, self.base_i = bold, italic
        self.edit.setStyleSheet(
            "QTextEdit { font-family: 'Garamond'; font-size: 21px; "
            f"font-weight: {'bold' if bold else 'normal'}; font-style: {'italic' if italic else 'normal'}; }}")

    # -- mise en forme
    def _fmt(self, b: bool, i: bool, u: bool = False) -> QTextCharFormat:
        f = QTextCharFormat()
        f.setFontWeight(QFont.Bold if b else QFont.Normal)
        f.setFontItalic(i)
        f.setFontUnderline(u)
        return f

    def _toggle(self, which: str, from_key=False):
        cur = self.edit.currentCharFormat()
        b = cur.fontWeight() >= QFont.DemiBold if cur.hasProperty(QTextFormat.FontWeight) else self.base_b
        i = cur.fontItalic() if cur.hasProperty(QTextFormat.FontItalic) else self.base_i
        u = cur.fontUnderline() if cur.hasProperty(QTextFormat.TextUnderlineStyle) else False
        if which == "b":
            b = not b
        elif which == "i":
            i = not i
        else:
            u = not u
        self.edit.mergeCurrentCharFormat(self._fmt(b, i, u))
        self.edit.setFocus()
        self._sync_buttons()

    def _sync_buttons(self):
        cur = self.edit.currentCharFormat()
        b = cur.fontWeight() >= QFont.DemiBold if cur.hasProperty(QTextFormat.FontWeight) else self.base_b
        i = cur.fontItalic() if cur.hasProperty(QTextFormat.FontItalic) else self.base_i
        u = cur.fontUnderline() if cur.hasProperty(QTextFormat.TextUnderlineStyle) else False
        for w in (self.btn_b, self.btn_i, self.btn_u):
            w.blockSignals(True)
        self.btn_b.setChecked(b)
        self.btn_i.setChecked(i)
        self.btn_u.setChecked(u)
        for w in (self.btn_b, self.btn_i, self.btn_u):
            w.blockSignals(False)

    def _on_text(self):
        if not self._loading:
            self.changed.emit()

    # -- conversion balisage <-> document
    def set_markup(self, src: str):
        self._loading = True
        self.edit.clear()
        cur = QTextCursor(self.edit.document())
        for n, para in enumerate(parse_markup(src, self.base_b, self.base_i)):
            if n:
                cur.insertBlock()
            for text, b, i, u in para:
                cur.insertText(text, self._fmt(b, i, u))
        self.edit.setCurrentCharFormat(self._fmt(self.base_b, self.base_i))
        self.edit.moveCursor(QTextCursor.Start)
        self._loading = False
        self._sync_buttons()

    def markup(self) -> str:
        doc = self.edit.document()
        cur = QTextCursor(doc)
        out = []
        block = doc.begin()
        first = True
        while block.isValid():
            if not first:
                out.append("\n")
            first = False
            runs = []          # [(texte, gras, italique)] regroupés
            start = block.position()
            for pos in range(start, start + block.length() - 1):
                cur.setPosition(pos)
                cur.setPosition(pos + 1, QTextCursor.KeepAnchor)
                fmt = cur.charFormat()
                b = fmt.fontWeight() >= QFont.DemiBold if fmt.hasProperty(QTextFormat.FontWeight) else self.base_b
                i = fmt.fontItalic() if fmt.hasProperty(QTextFormat.FontItalic) else self.base_i
                u = fmt.fontUnderline() if fmt.hasProperty(QTextFormat.TextUnderlineStyle) else False
                ch = cur.selectedText()
                if runs and runs[-1][1] == b and runs[-1][2] == i and runs[-1][3] == u:
                    runs[-1][0] += ch
                else:
                    runs.append([ch, b, i, u])
            for txt, b, i, u in runs:
                txt = (txt.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                       .replace("\u2028", "\n").replace("\u2029", "\n"))
                if b != self.base_b:
                    txt = f"<b>{txt}</b>"
                if i != self.base_i:
                    txt = f"<i>{txt}</i>"
                if u:
                    txt = f"<u>{txt}</u>"
                out.append(txt)
            block = block.next()
        return "".join(out).replace("</b><b>", "").replace("</i><i>", "").replace("</u><u>", "")


# ----------------------------------------------------------------------------- aperçu interactif
def _rot(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


class Preview(QWidget):
    """Carte rendue + sélection/déplacement/redimensionnement/rotation des éléments à la souris."""

    selected = Signal(object)                    # clé | None
    geometryChanged = Signal(str, dict, bool)    # clé, {cx, cy, w, h, rot}, final
    wheelScaled = Signal(str, float)
    nudged = Signal(float, float)
    deleteRequested = Signal()
    editRequested = Signal(str)
    filesDropped = Signal(list)

    TOL = 11
    ROT_DIST = 32

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(360, 520)
        self.img: QImage | None = None
        self.size_card = (768, 1152)
        self.items: list[dict] = []
        self.sel: str | None = None
        self.locks: dict[str, bool] = {}
        self._hover: str | None = None
        self._drag = None

    def set_state(self, img: QImage, items: list, sel, locks: dict):
        self.img = img
        self.size_card = (img.width(), img.height()) if img else self.size_card
        self.items, self.sel, self.locks = items, sel, locks
        self.update()

    def item(self, key):
        return next((i for i in self.items if i["key"] == key), None)

    # -- géométrie
    def _geom(self):
        W, H = self.size_card
        m = 20
        s = min((self.width() - 2 * m) / W, (self.height() - 2 * m) / H)
        return s, (self.width() - W * s) / 2, (self.height() - H * s) / 2

    def _to_card(self, pos) -> QPointF:
        s, ox, oy = self._geom()
        return QPointF((pos.x() - ox) / s, (pos.y() - oy) / s)

    @staticmethod
    def _local(it, p):
        return _rot(p.x() - it["cx"], p.y() - it["cy"], -it["rot"])

    @staticmethod
    def _glob(it, lx, ly):
        x, y = _rot(lx, ly, it["rot"])
        return QPointF(it["cx"] + x, it["cy"] + y)

    def _handles(self, it):
        hs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        if not it["uniform"]:
            hs += [(0, -1), (1, 0), (0, 1), (-1, 0)]
        return hs

    def _hit_handle(self, it, p):
        s, _, _ = self._geom()
        tol = self.TOL / s
        if it["rotatable"]:
            r = self._glob(it, 0, -it["h"] / 2 - self.ROT_DIST / s)
            if math.hypot(r.x() - p.x(), r.y() - p.y()) <= tol:
                return "rotate"
        if it["resizable"]:
            for hx, hy in self._handles(it):
                g = self._glob(it, hx * it["w"] / 2, hy * it["h"] / 2)
                if math.hypot(g.x() - p.x(), g.y() - p.y()) <= tol:
                    return (hx, hy)
        return None

    def _hit_item(self, p):
        objs = [i for i in self.items if i["key"].startswith("obj:")]
        stru = [i for i in self.items if not i["key"].startswith("obj:")]
        for it in list(reversed(objs)) + list(reversed(stru)):
            lx, ly = self._local(it, p)
            if abs(lx) <= it["w"] / 2 and abs(ly) <= it["h"] / 2:
                return it["key"]
        return None

    # -- dessin
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#1c1b19"))
        if not self.img:
            return
        s, ox, oy = self._geom()
        target = QRectF(ox, oy, self.size_card[0] * s, self.size_card[1] * s)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRoundedRect(target.translated(0, 4).adjusted(-2, -2, 2, 2), 6, 6)
        p.drawImage(target, self.img)
        for key in (self._hover, self.sel):
            it = self.item(key) if key else None
            if it:
                self._draw_outline(p, it, s, ox, oy, selected=(key == self.sel))

    def _draw_outline(self, p: QPainter, it, s, ox, oy, selected):
        locked = self.locks.get(it["key"], False)
        p.save()
        p.translate(ox + it["cx"] * s, oy + it["cy"] * s)
        p.rotate(it["rot"])
        r = QRectF(-it["w"] * s / 2, -it["h"] * s / 2, it["w"] * s, it["h"] * s)
        col = QColor("#8d8576") if locked else QColor(GOLD)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(col, 1.6 if selected else 1.0, Qt.DashLine if (locked or not selected) else Qt.SolidLine))
        p.drawRect(r)
        if locked and selected:
            self._padlock(p, r.topLeft() + QPointF(14, 14))
        if selected and not locked:
            p.setPen(QPen(QColor("#1c1b19"), 1))
            p.setBrush(QColor(GOLD))
            if it["resizable"]:
                for hx, hy in self._handles(it):
                    c = QPointF(hx * r.width() / 2, hy * r.height() / 2)
                    p.drawRect(QRectF(c.x() - 5, c.y() - 5, 10, 10))
            if it["rotatable"]:
                c = QPointF(0, r.top() - self.ROT_DIST)
                p.setPen(QPen(QColor(GOLD), 1.2))
                p.drawLine(QPointF(0, r.top()), c)
                p.setBrush(QColor(GOLD))
                p.drawEllipse(c, 6, 6)
        p.restore()

    @staticmethod
    def _padlock(p: QPainter, c: QPointF):
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 170))
        p.drawRoundedRect(QRectF(c.x() - 12, c.y() - 12, 24, 24), 5, 5)
        p.setBrush(QColor("#d8d0bf"))
        p.drawRoundedRect(QRectF(c.x() - 6, c.y() - 1, 12, 9), 2, 2)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#d8d0bf"), 2))
        p.drawArc(QRectF(c.x() - 4, c.y() - 8, 8, 10), 0, 180 * 16)
        p.restore()

    # -- souris
    def mouseMoveEvent(self, e):
        p = self._to_card(e.position())
        if self._drag:
            self._do_drag(p, e, final=False)
            return
        cur = Qt.ArrowCursor
        hov = None
        it = self.item(self.sel) if self.sel else None
        if it and not self.locks.get(it["key"], False):
            h = self._hit_handle(it, p)
            if h == "rotate":
                cur = Qt.PointingHandCursor
            elif h:
                cur = {(0, 0): Qt.SizeAllCursor}.get(h, Qt.SizeFDiagCursor if h[0] * h[1] > 0
                                                     else Qt.SizeHorCursor if h[1] == 0
                                                     else Qt.SizeVerCursor if h[0] == 0 else Qt.SizeBDiagCursor)
        if cur == Qt.ArrowCursor:
            hov = self._hit_item(p)
            if hov and not self.locks.get(hov, False):
                cur = Qt.SizeAllCursor
        self.setCursor(QCursor(cur))
        if hov != self._hover:
            self._hover = hov
            self.update()

    def mousePressEvent(self, e):
        self.setFocus()
        if e.button() != Qt.LeftButton:
            return
        p = self._to_card(e.position())
        it = self.item(self.sel) if self.sel else None
        mode = None
        if it and not self.locks.get(it["key"], False):
            h = self._hit_handle(it, p)
            if h:
                mode = h
        if mode is None:
            key = self._hit_item(p)
            if key != self.sel:
                self.sel = key
                self.selected.emit(key)
            it = self.item(key) if key else None
            if it and not self.locks.get(key, False):
                mode = "move"
        if mode is not None and it is not None:
            self._drag = {"mode": mode, "key": it["key"], "p0": p, "g0": dict(it), "moved": False}
        self.update()

    def mouseDoubleClickEvent(self, e):
        key = self._hit_item(self._to_card(e.position()))
        if key:
            self.editRequested.emit(key)

    def mouseReleaseEvent(self, e):
        if self._drag:
            self._do_drag(self._to_card(e.position()), e, final=True)
            self._drag = None
            self.update()

    def _do_drag(self, p: QPointF, e, final: bool):
        d = self._drag
        g = d["g0"]
        mode = d["mode"]
        out = {"cx": g["cx"], "cy": g["cy"], "w": g["w"], "h": g["h"], "rot": g["rot"]}
        if mode == "move":
            out["cx"] = g["cx"] + p.x() - d["p0"].x()
            out["cy"] = g["cy"] + p.y() - d["p0"].y()
            if abs(out["cx"] - self.size_card[0] / 2) < 6:
                out["cx"] = self.size_card[0] / 2
        elif mode == "rotate":
            ang = math.degrees(math.atan2(p.y() - g["cy"], p.x() - g["cx"])) + 90
            ang = (ang + 180) % 360 - 180
            near = round(ang / 15) * 15
            if abs(ang - near) < 4:
                ang = near
            out["rot"] = ang
        else:
            hx, hy = mode
            lx, ly = self._local(g, p)
            if g["uniform"]:
                q0x, q0y = hx * g["w"] / 2, hy * g["h"] / 2
                k = max(0.03, (lx * q0x + ly * q0y) / (q0x * q0x + q0y * q0y))
                out["w"], out["h"] = g["w"] * k, g["h"] * k
            else:
                nw, nh = g["w"], g["h"]
                dxl = dyl = 0.0
                if hx:
                    nw = max(10.0, hx * lx + g["w"] / 2)
                    dxl = hx * (nw - g["w"]) / 2
                if hy:
                    nh = max(10.0, hy * ly + g["h"] / 2)
                    dyl = hy * (nh - g["h"]) / 2
                c = self._glob(g, dxl, dyl)
                out.update(cx=c.x(), cy=c.y(), w=nw, h=nh)
        self.geometryChanged.emit(d["key"], out, final)

    def wheelEvent(self, e):
        it = self.item(self.sel) if self.sel else None
        if not it or self.locks.get(it["key"], False) or not it["resizable"]:
            return
        p = self._to_card(e.position())
        lx, ly = self._local(it, p)
        if abs(lx) <= it["w"] / 2 + 20 and abs(ly) <= it["h"] / 2 + 20:
            self.wheelScaled.emit(it["key"], 1.06 ** (e.angleDelta().y() / 120.0))

    def keyPressEvent(self, e):
        k = e.key()
        step = 10 if e.modifiers() & Qt.ShiftModifier else 1
        if k in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            self.nudged.emit({Qt.Key_Left: -step, Qt.Key_Right: step}.get(k, 0),
                             {Qt.Key_Up: -step, Qt.Key_Down: step}.get(k, 0))
        elif k == Qt.Key_Delete:
            self.deleteRequested.emit()
        elif k == Qt.Key_Escape:
            self.selected.emit(None)
        else:
            super().keyPressEvent(e)

    def leaveEvent(self, _e):
        self._hover = None
        self.update()

    # -- glisser-déposer d'images
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        files = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if files:
            self.filesDropped.emit(files)


# ----------------------------------------------------------------------------- section d'inspecteur
class Section(QFrame):
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("section")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 14)
        lay.setSpacing(8)
        head = QLabel(title.upper())
        head.setObjectName("sectionTitle")
        lay.addWidget(head)
        self.body = QVBoxLayout()
        self.body.setSpacing(8)
        lay.addLayout(self.body)

    def add(self, w):
        self.body.addWidget(w)
        return w

    def add_labeled(self, text: str, w):
        lab = QLabel(text)
        lab.setObjectName("fieldLabel")
        self.body.addWidget(lab)
        self.body.addWidget(w)
        w._label = lab
        return w


# ----------------------------------------------------------------------------- peintures & polices
from PySide6.QtGui import QIcon, QPixmap, QLinearGradient, QBrush  # noqa: E402
from PySide6.QtWidgets import QColorDialog, QComboBox, QMenu, QPushButton  # noqa: E402


def swatch_pixmap(peinture: dict | None, w=44, h=22) -> QPixmap:
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor("#5a544c"), 1))
    if peinture and peinture.get("type") == "degrade":
        g = QLinearGradient(0, 0, 0, h)
        for st in peinture.get("stops", []):
            g.setColorAt(max(0.0, min(1.0, st["pos"])), QColor(st["couleur"]))
        p.setBrush(g)
    else:
        p.setBrush(QColor((peinture or {}).get("couleur", "#000000")))
    p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 4, 4)
    p.end()
    return pm


class PeintureButton(QPushButton):
    """Bouton « couleur / dégradé » : liste des dégradés (fournis + les vôtres), couleur unie, éditeur."""

    changed = Signal(dict)

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.value: dict = {"type": "couleur", "couleur": "#000000"}
        self.setMinimumWidth(150)
        self.setStyleSheet("text-align:left; padding:4px 8px;")
        self.clicked.connect(self._menu)
        self._refresh()

    def set_value(self, v: dict):
        self.value = v or {"type": "couleur", "couleur": "#000000"}
        self._refresh()

    def _refresh(self):
        self.setIcon(QIcon(swatch_pixmap(self.value)))
        self.setIconSize(QSize(44, 22))
        self.setText("  " + (self.value.get("nom", tr("Dégradé")) if self.value.get("type") == "degrade"
                             else self.value.get("couleur", "").upper()))

    def _emit(self, v):
        self.value = v
        self._refresh()
        self.changed.emit(v)

    def _menu(self):
        from .dialogs import GradientDialog
        m = QMenu(self)
        for did, d in self.data.degrades.items():
            pe = self.data.peinture_degrade(did)
            a = m.addAction(QIcon(swatch_pixmap(pe, 44, 18)), dname(d) + (tr("  (à vous)") if d.get("_origine") == "USERDATA" else ""))
            a.triggered.connect(lambda _=False, pe=pe: self._emit(pe))
        m.addSeparator()
        a_col = m.addAction(tr("Couleur unie…"))
        a_edit = m.addAction(tr("Modifier ce dégradé…")) if self.value.get("type") == "degrade" else None
        a_new = m.addAction(tr("Nouveau dégradé…"))
        r = m.exec(self.mapToGlobal(self.rect().bottomLeft()))
        if r is None:
            return
        if r == a_col:
            c = QColorDialog.getColor(QColor(self.value.get("couleur", "#000000")) if self.value.get("type") == "couleur"
                                      else QColor("#000000"), self, tr("Couleur unie"))
            if c.isValid():
                self._emit({"type": "couleur", "couleur": c.name()})
        elif r in (a_edit, a_new):
            base = self.value if (r == a_edit) else {"type": "degrade", "nom": tr("Mon dégradé"),
                                                    "stops": [{"pos": 0.0, "couleur": "#ffffff"}, {"pos": 1.0, "couleur": "#808080"}]}
            if base.get("type") != "degrade":
                base = {"type": "degrade", "nom": tr("Mon dégradé"), "stops": [{"pos": 0.0, "couleur": "#ffffff"}, {"pos": 1.0, "couleur": "#808080"}]}
            dlg = GradientDialog(self.data, base, self)
            if dlg.exec():
                self._emit(dlg.result_value())


class FontCombo(QComboBox):
    """Choix de police : celles du dossier POLICES d'abord, puis celles du système (signalées)."""

    changed = Signal(str)

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.setMaxVisibleItems(18)
        self.setMinimumWidth(170)
        self.fill()
        self.activated.connect(lambda i: self.changed.emit(self.itemData(i)))

    def fill(self):
        self.blockSignals(True)
        self.clear()
        last = None
        for f in self.data.font_list():
            if f["source"] != last and f["source"] == "système" and self.count():
                self.insertSeparator(self.count())
            last = f["source"]
            label = f["famille"] + ("" if f["source"] != "système" else tr("   · système")) + (tr("   · perso") if f["source"] == "perso" else "")
            self.addItem(label, f["famille"])
            self.setItemData(self.count() - 1, QFont(f["famille"], 11), Qt.FontRole)
        self.blockSignals(False)

    def set_family(self, fam: str):
        i = self.findData(fam)
        if i < 0:
            self.addItem(fam + tr("   · introuvable"), fam)
            i = self.count() - 1
        self.blockSignals(True)
        self.setCurrentIndex(i)
        self.blockSignals(False)


# ----------------------------------------------------------------------------- liste réordonnable
from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtWidgets import QAbstractItemView, QListWidget  # noqa: E402


class ReorderList(QListWidget):
    """Galerie en icônes dont le glisser-déposer RÉORDONNE les éléments (trait doré = point d'insertion)."""

    reordered = Signal(int, int)        # ancien rang, nouveau rang

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListWidget.IconMode)
        self.setMovement(QListWidget.Static)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDrop)
        self.setDropIndicatorShown(False)
        self._src = None
        self._ind: QRect | None = None

    def startDrag(self, actions):
        self._src = self.currentRow()
        super().startDrag(Qt.MoveAction)
        self._src = None
        self._ind = None
        self.viewport().update()

    def _target(self, pos):
        """(rang d'insertion 0..n, rectangle du repère) selon la position du curseur."""
        n = self.count()
        vis = [i for i in range(n) if not self.item(i).isHidden()]
        if not vis:
            return 0, None
        best, bd = None, 1e18
        for i in vis:
            r = self.visualItemRect(self.item(i))
            c = r.center()
            d = (c.x() - pos.x()) ** 2 + (c.y() - pos.y()) ** 2 * 0.25
            if d < bd:
                best, bd = i, d
        r = self.visualItemRect(self.item(best))
        last = self.visualItemRect(self.item(vis[-1]))
        if pos.y() > last.bottom() or (best == vis[-1] and pos.x() >= r.center().x() and abs(pos.y() - r.center().y()) < r.height()):
            if best == vis[-1] and pos.x() >= r.center().x():
                return vis[-1] + 1, QRect(r.right() - 2, r.top() + 4, 4, r.height() - 8)
        if pos.x() < r.center().x():
            return best, QRect(r.left() - 2, r.top() + 4, 4, r.height() - 8)
        return best + 1, QRect(r.right() - 2, r.top() + 4, 4, r.height() - 8)

    def dragEnterEvent(self, e):
        if self._src is not None:
            e.setDropAction(Qt.MoveAction)
            e.accept()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if self._src is None:
            e.ignore()
            return
        _t, rect = self._target(e.position().toPoint())
        self._ind = rect
        e.setDropAction(Qt.MoveAction)
        e.accept()
        self.viewport().update()

    def dragLeaveEvent(self, e):
        self._ind = None
        self.viewport().update()

    def dropEvent(self, e):
        src = self._src
        if src is None:
            e.ignore()
            return
        t, _r = self._target(e.position().toPoint())
        self._ind = None
        e.setDropAction(Qt.IgnoreAction)      # on gère le déplacement nous-mêmes
        e.accept()
        new = t - 1 if t > src else t
        if new != src and 0 <= new < self.count():
            self.move_row(src, new)
        self.viewport().update()

    def move_row(self, src: int, new: int):
        it = self.takeItem(src)
        self.insertItem(new, it)
        self.setCurrentRow(new)
        self.reordered.emit(src, new)

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._ind is not None:
            p = QPainter(self.viewport())
            p.fillRect(self._ind, QColor(GOLD))
