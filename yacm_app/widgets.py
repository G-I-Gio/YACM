"""Widgets sur mesure : éditeur de texte riche (gras/italique), aperçu interactif, sections."""
from __future__ import annotations

import logging
import math
import weakref

from .touches_format import TouchesFormat
from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QTextOption, QWheelEvent, QColor, QCursor, QFont, QImage, QPainter, QPen,
                           QTextCharFormat, QTextCursor, QTextFormat)
from PySide6.QtWidgets import (QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QScrollBar, QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QSpinBox, QTextEdit, QToolButton, QVBoxLayout, QWidget)

from yacm_engine.i18n import tr
from yacm_engine.draw import POLICE_REPLI, parse_markup

GOLD = "#c9a24b"


_log = logging.getLogger("yacm")


class GardeMolette(QObject):
    """Filtre d'application : la molette ne change jamais une valeur par mégarde quand la souris passe sur un champ en faisant défiler un panneau.
    - liste déroulante : jamais (la liste ouverte, popup, garde sa molette) ;
    - champ numérique (QSpinBox…) et curseur : seulement après un CLIC SUR CE CHAMP, tant qu'il garde le focus et que le curseur est sur lui.
      Le focus ne suffit pas (il peut venir de Tab, de l'activation de la fenêtre ou du programme) : c'est le clic qui arme la molette.
      Le curseur peut sortir du champ sans lui retirer le focus (le clavier agit toujours dessus) ; en y revenant, il faut recliquer pour
      que la molette agisse à nouveau.
    Sinon l'événement est transmis au panneau défilant qui contient le champ, qui défile normalement.
    En mode debug, chaque molette acceptée par un champ est consignée (champ, focus) pour retrouver un comportement inattendu."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._arme: set = set()                       # champs sur lesquels on a cliqué (focus gardé, curseur n'en est pas sorti)

    @staticmethod
    def _champ(obj):
        """Champ numérique ou curseur visé par l'événement (la zone de saisie interne d'un QSpinBox compte pour lui)."""
        if isinstance(obj, QScrollBar):              # les barres de défilement gardent leur molette (sinon boucle avec le panneau)
            return None
        if isinstance(obj, (QAbstractSpinBox, QAbstractSlider)):
            return obj
        p = obj.parent() if isinstance(obj, QWidget) else None
        return p if isinstance(p, QAbstractSpinBox) else None

    @staticmethod
    def _focus(cible) -> bool:
        return cible.hasFocus() or (isinstance(cible, QAbstractSpinBox) and cible.lineEdit() is not None and cible.lineEdit().hasFocus())

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Polish and isinstance(obj, (QAbstractSpinBox, QAbstractSlider, QComboBox)):
            self._sans_focus_molette(obj)
            return False
        if t not in (QEvent.MouseButtonPress, QEvent.FocusOut, QEvent.Leave, QEvent.Wheel) or not isinstance(obj, QWidget):
            return False
        if t == QEvent.Wheel:
            return self._molette(obj, ev)
        cible = self._champ(obj)
        if cible is None:
            return False
        if t == QEvent.MouseButtonPress:
            self._arme.add(cible)                     # le clic donne aussi le focus au champ
        elif t == QEvent.FocusOut:
            self._arme.discard(cible)
        elif t == QEvent.Leave and obj is cible:      # le curseur quitte le champ : la molette redevient celle de la page
            self._arme.discard(cible)
        return False

    @staticmethod
    def _sans_focus_molette(w):
        """Politique de focus « WheelFocus » (défaut de Qt pour ces widgets) : tourner la molette donne le focus au champ survolé. On la remplace par
        « StrongFocus » (Tab ou clic seulement)."""
        if w.focusPolicy() == Qt.WheelFocus:
            w.setFocusPolicy(Qt.StrongFocus)

    def _molette(self, obj, ev):
        if isinstance(obj, QComboBox):
            cible = obj
        else:
            cible = self._champ(obj)
            if cible is None:
                return False
            self._sans_focus_molette(cible)
            if cible in self._arme and self._focus(cible):
                _log.debug("molette acceptée : %s %s", type(cible).__name__, cible.objectName() or "")
                return False                         # champ cliqué, toujours actif, curseur dessus : la molette change sa valeur
            self._arme.discard(cible)
        p = cible.parentWidget()
        while p is not None and not isinstance(p, QAbstractScrollArea):
            p = p.parentWidget()
        if p is not None:                           # le panneau défilant qui contient le champ défile à sa place
            ev.ignore()
            vp = p.viewport()
            pos = vp.mapFromGlobal(ev.globalPosition().toPoint())          # position dans le panneau (et non dans le champ) : aucun champ voisin ne reçoit le focus
            QApplication.sendEvent(vp, QWheelEvent(QPointF(pos), ev.globalPosition(), ev.pixelDelta(), ev.angleDelta(), ev.buttons(), ev.modifiers(),
                                                   ev.phase(), ev.inverted()))
        return True


EDITOR_FONT = [POLICE_REPLI]          # police des zones de saisie de texte : celle du pack (mise à jour par interface.Ctx)


def _spin(lo, hi, suffix="", w=84):
    s = QSpinBox()
    s.setRange(lo, hi)
    if suffix:
        s.setSuffix(suffix)
    s.setMinimumWidth(w)
    s.setKeyboardTracking(False)
    return s


def _row(*widgets):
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
class _EditeurTab(QTextEdit):
    """QTextEdit où Tab insère une vraie tabulation (retrait), Maj+Tab la retire, Entrée garde le retrait de la ligne,
    et Entrée sur une ligne qui ne contient que des tabulations met fin au retrait (comme dans un traitement de texte)."""

    def keyPressEvent(self, e):
        key, mods = e.key(), e.modifiers()
        if mods & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            return super().keyPressEvent(e)
        cur = self.textCursor()
        if key == Qt.Key_Tab:
            if cur.hasSelection() and cur.document().findBlock(cur.selectionStart()) != cur.document().findBlock(cur.selectionEnd()):
                self._par_lignes(lambda t: "\t" + t)
            else:
                cur.insertText("\t")
            return
        if key == Qt.Key_Backtab:
            self._par_lignes(lambda t: t[1:] if t.startswith("\t") else t)
            return
        if key in (Qt.Key_Return, Qt.Key_Enter) and not cur.hasSelection():
            texte = cur.block().text()
            lead = len(texte) - len(texte.lstrip("\t"))
            if lead and lead == len(texte):                    # ligne de tabulations seules : on coupe le retrait
                cur.beginEditBlock()
                cur.movePosition(QTextCursor.StartOfBlock)
                cur.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
                cur.removeSelectedText()
                cur.insertBlock()
                cur.endEditBlock()
                self.setTextCursor(cur)
                return
            if lead:
                cur.insertBlock()
                cur.insertText("\t" * lead)
                return
        super().keyPressEvent(e)

    def _par_lignes(self, f):
        """Applique f au texte de chaque ligne touchée par la sélection (ou de la ligne du curseur)."""
        cur = self.textCursor()
        doc = cur.document()
        b0, b1 = doc.findBlock(cur.selectionStart()), doc.findBlock(cur.selectionEnd())
        cur.beginEditBlock()
        b = b0
        while b.isValid():
            c = QTextCursor(b)
            c.movePosition(QTextCursor.StartOfBlock)
            c.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
            nouveau = f(c.selectedText())
            if nouveau != c.selectedText():
                c.insertText(nouveau)
            if b == b1:
                break
            b = b.next()
        cur.endEditBlock()


class RichEdit(QWidget):
    """Zone de texte avec boutons Gras / Italique. Stocke le style sous forme de balises <b> <i>
    (inversion par rapport au style de base du bloc : lore = gras italique, règles = gras)."""

    changed = Signal()
    _marques = False                       # afficher tabulations, espaces et fins de paragraphe (réglage commun à tous les éditeurs)
    _instances: "weakref.WeakSet" = weakref.WeakSet()
    sur_marques = None                     # rappel appelé avec le nouvel état quand l'utilisateur bascule (pour l'enregistrer)

    @classmethod
    def regler_marques(cls, actif: bool, notifier: bool = False):
        cls._marques = bool(actif)
        for ed in list(cls._instances):
            ed._appliquer_marques()
        if notifier and cls.sur_marques:
            cls.sur_marques(cls._marques)

    def __init__(self, base_bold: bool, base_italic: bool, height: int = 110, parent=None):
        super().__init__(parent)
        self.base_b, self.base_i = base_bold, base_italic
        RichEdit._instances.add(self)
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
        self.btn_marques = QToolButton(text="¶")
        self.btn_marques.setCheckable(True)
        self.btn_marques.setToolTip(tr("Afficher les tabulations, les espaces et les fins de paragraphe"))
        self.btn_marques.setFixedSize(30, 26)
        self.btn_marques.setObjectName("fmtButton")
        self.btn_marques.clicked.connect(lambda on: RichEdit.regler_marques(on, True))
        bar.addWidget(self.btn_marques)
        self.hint = QLabel("")
        self.hint.setObjectName("muted")
        bar.addWidget(self.hint)
        lay.addLayout(bar)

        self.edit = _EditeurTab()
        self.edit.setAcceptRichText(False)
        self.edit.setMinimumHeight(height)
        self.edit.setTabChangesFocus(False)
        self.edit.setTabStopDistance(42.0)                 # 2 cadratins de la police de l'éditeur (21 px)
        self.edit.setStyleSheet(
            f"QTextEdit {{ font-family: '{EDITOR_FONT[0]}'; font-size: 21px; "
            f"font-weight: {'bold' if base_bold else 'normal'}; font-style: {'italic' if base_italic else 'normal'}; }}")
        lay.addWidget(self.edit)

        self.btn_b.clicked.connect(lambda: self._toggle("b"))
        self.btn_i.clicked.connect(lambda: self._toggle("i"))
        self.btn_u.clicked.connect(lambda: self._toggle("u"))
        TouchesFormat(self.edit, self._toggle)   # Ctrl+B / I / U
        self._appliquer_marques()
        self.edit.textChanged.connect(self._on_text)
        self.edit.cursorPositionChanged.connect(self._sync_buttons)
        self.edit.currentCharFormatChanged.connect(lambda _f: self._sync_buttons())

    def _appliquer_marques(self):
        opt = self.edit.document().defaultTextOption()
        opt.setFlags(QTextOption.ShowTabsAndSpaces | QTextOption.ShowLineAndParagraphSeparators if RichEdit._marques else QTextOption.Flag(0))
        self.edit.document().setDefaultTextOption(opt)
        self.btn_marques.setChecked(RichEdit._marques)

    def set_base(self, bold: bool, italic: bool):
        """Style de base du bloc (selon le type de carte) : les balises ne notent que l'écart avec lui."""
        self.base_b, self.base_i = bold, italic
        self.edit.setStyleSheet(
            f"QTextEdit {{ font-family: '{EDITOR_FONT[0]}'; font-size: 21px; "
            f"font-weight: {'bold' if bold else 'normal'}; font-style: {'italic' if italic else 'normal'}; }}")

    # -- mise en forme
    def _fmt(self, b: bool, i: bool, u: bool = False) -> QTextCharFormat:
        f = QTextCharFormat()
        f.setFontWeight(QFont.Bold if b else QFont.Normal)
        f.setFontItalic(i)
        f.setFontUnderline(u)
        return f

    def _toggle(self, which: str):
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
        self.size_card = (2, 3)           # provisoire : remplacé par la taille de l'image rendue
        self.items: list[dict] = []
        self.sel: str | None = None
        self.locks: dict[str, bool] = {}
        self._hover: str | None = None
        self._drag = None

    def set_state(self, img: QImage, items: list, sel, locks: dict, size=None, marge=None):
        """`size` = taille de la carte (unités de carte) : l'image peut être rendue en plus petit pendant un déplacement."""
        self.img = img
        self.size_card = tuple(size) if size else ((img.width(), img.height()) if img else self.size_card)
        self.items, self.sel, self.locks = items, sel, locks
        self.marge = marge                  # (dx, dy, k) : les éléments sont en coordonnées de dessin, réduit et centré dans la carte
        self.update()

    def item(self, key):
        return next((i for i in self.items if i["key"] == key), None)

    # -- géométrie
    def _geom(self):
        W, H = self.size_card
        m = 20
        s = min((self.width() - 2 * m) / W, (self.height() - 2 * m) / H)
        return s, (self.width() - W * s) / 2, (self.height() - H * s) / 2

    def _geom_dessin(self):
        """Comme `_geom`, pour les coordonnées de dessin : tient compte de la marge du style (dessin réduit et décalé dans la carte)."""
        s, ox, oy = self._geom()
        dx, dy, k = getattr(self, "marge", None) or (0.0, 0.0, 1.0)
        return s * k, ox + dx * s, oy + dy * s

    def _to_card(self, pos) -> QPointF:
        s, ox, oy = self._geom_dessin()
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
        s, _, _ = self._geom_dessin()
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
    def _scaled_img(self, w: int, h: int) -> QImage:
        """Carte mise à la taille d'affichage, une seule fois par image rendue (les survols ne redéclenchent pas la mise à l'échelle)."""
        key = (self.img.cacheKey(), w, h)
        if getattr(self, "_sc_key", None) != key:
            self._sc = self.img if (self.img.width(), self.img.height()) == (w, h) else \
                self.img.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            self._sc_key = key
        return self._sc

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
        w, h = max(1, round(target.width())), max(1, round(target.height()))
        p.drawImage(QPointF(round(target.x()), round(target.y())), self._scaled_img(w, h))
        for key in (self._hover, self.sel):
            it = self.item(key) if key else None
            if it:
                sd, ox2, oy2 = self._geom_dessin()
                self._draw_outline(p, it, sd, ox2, oy2, selected=(key == self.sel))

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

# ----------------------------------------------------------------------------- polices (le sélecteur de peinture est dans widgets_peinture.py)
def _sans_accent(texte: str) -> str:
    """Texte en minuscules sans accents, pour comparer ce qu'on tape à un nom de police."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(texte)) if not unicodedata.combining(c)).lower()


class _ListePolices(QFrame):
    """Fenêtre de choix d'une police : champ « Rechercher une police… » au-dessus de la liste, qui se réduit pendant la frappe."""

    def __init__(self, combo: "FontCombo"):
        super().__init__(combo, Qt.Popup)
        from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem
        self.combo = combo
        self.setFrameShape(QFrame.StyledPanel)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText(tr("Rechercher une police…"))
        self.recherche.setClearButtonEnabled(True)
        self.recherche.textChanged.connect(self._filtrer)
        self.recherche.installEventFilter(self)
        lay.addWidget(self.recherche)
        self.liste = QListWidget()
        self.liste.setUniformItemSizes(True)
        self.liste.itemClicked.connect(lambda it: self._choisir(it))
        lay.addWidget(self.liste, 1)
        self.vide = QLabel(tr("Aucune police ne correspond."))
        self.vide.setObjectName("muted")
        self.vide.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.vide)
        self._items = []                         # (item, texte comparé, est un titre de section)
        for i in range(combo.count()):
            fam = combo.itemData(i)
            if fam is None:                      # séparateur du combo : devient un titre de section
                continue
            it = QListWidgetItem(combo.itemText(i))
            it.setData(Qt.UserRole, fam)
            it.setFont(QFont(fam, 11))
            try:
                from PySide6.QtGui import QFontDatabase
                st = QFontDatabase.styles(fam)
                if st:
                    it.setToolTip(fam + " : " + ", ".join(st))
            except Exception:                    # pragma: no cover - base de polices indisponible
                _log.debug("styles de la police %s indisponibles", fam, exc_info=True)
            self.liste.addItem(it)
            self._items.append((it, _sans_accent(fam)))
            if fam == combo.currentData():
                self.liste.setCurrentItem(it)
        self.resize(max(combo.width(), 300), 380)
        self._filtrer("")

    def _filtrer(self, texte: str):
        mots = _sans_accent(texte).split()
        premier = None
        for it, nom in self._items:
            ok = all(m in nom for m in mots)
            it.setHidden(not ok)
            if ok and premier is None:
                premier = it
        self.vide.setVisible(premier is None)
        self.liste.setVisible(premier is not None)
        if premier is not None and (not mots or self.liste.currentItem() is None or self.liste.currentItem().isHidden()):
            self.liste.setCurrentItem(premier)

    def _choisir(self, it):
        self.close()
        self.combo.choisir(it.data(Qt.UserRole))

    def eventFilter(self, obj, ev):
        if obj is self.recherche and ev.type() == QEvent.KeyPress:
            k = ev.key()
            if k in (Qt.Key_Return, Qt.Key_Enter):
                it = self.liste.currentItem()
                if it is not None and not it.isHidden():
                    self._choisir(it)
                return True
            if k in (Qt.Key_Down, Qt.Key_Up):
                vis = [it for it, _ in self._items if not it.isHidden()]
                cur = self.liste.currentItem()
                if vis:
                    j = vis.index(cur) if cur in vis else -1
                    self.liste.setCurrentItem(vis[max(0, min(len(vis) - 1, j + (1 if k == Qt.Key_Down else -1)))])
                return True
        return super().eventFilter(obj, ev)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.recherche.setFocus()
        it = self.liste.currentItem()
        if it is not None:
            self.liste.scrollToItem(it)


class FontCombo(QComboBox):
    """Choix de police : celles du dossier POLICES d'abord, puis celles du système (signalées).
    La liste s'ouvre avec un champ de recherche qui la réduit pendant la frappe."""

    changed = Signal(str)

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.setMaxVisibleItems(18)
        self.setMinimumWidth(170)
        self.fill()
        self._popup = None

    def showPopup(self):
        self._popup = _ListePolices(self)
        self._popup.move(self.mapToGlobal(self.rect().bottomLeft()))
        self._popup.show()

    def hidePopup(self):
        if self._popup is not None:
            self._popup.close()
            self._popup = None

    def choisir(self, fam: str):
        """Choix fait par l'utilisateur dans la liste : sélectionne la police et prévient."""
        i = self.findData(fam)
        if i >= 0:
            self.blockSignals(True)
            self.setCurrentIndex(i)
            self.blockSignals(False)
        self.changed.emit(fam)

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
