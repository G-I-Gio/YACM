"""Aperçu de la carte avec aides à l'édition facultatives : grille, aimantation, repères intelligents, zone de sécurité (jamais dessinés à l'export)."""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QWidget
from yacm_engine import aimantation as aim
from yacm_engine import alignement
from yacm_engine.i18n import tr
from .widgets import Preview

SEUIL_ECRAN = 6.0                                   # distance (pixels d'écran) à partir de laquelle un repère attire
ESPACEMENT_MIN_ECRAN = 7.0                          # grille trop serrée : on ne dessine qu'une ligne sur n
COULEUR_GRILLE, COULEUR_REPERE, COULEUR_SECURITE, COULEUR_LIEN = QColor(120, 200, 255), QColor(255, 79, 216), QColor(255, 190, 70), QColor(90, 220, 160)
COULEUR_MULTI = QColor(110, 170, 255)


@dataclass
class ReglagesAide:
    """Réglages d'édition d'un utilisateur (enregistrés dans la configuration, pas dans les cartes). Tout est éteint par défaut, sauf les repères."""
    grille: bool = False
    aimanter: bool = False
    reperes: bool = True
    securite: bool = False
    pas: float = 1.0
    unite: str = "mm"
    securite_mm: float = 3.0

    @classmethod
    def depuis(cls, brut) -> "ReglagesAide":
        """Lit un dictionnaire de configuration ; toute valeur absente ou invalide retombe sur la valeur par défaut."""
        r = cls()
        brut = brut if isinstance(brut, dict) else {}
        for nom in ("grille", "aimanter", "reperes", "securite"):
            if isinstance(brut.get(nom), bool):
                setattr(r, nom, brut[nom])
        for nom in ("pas", "securite_mm"):
            v = brut.get(nom)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v < 10000:
                setattr(r, nom, float(v))
        if brut.get("unite") in ("mm", "px"):
            r.unite = brut["unite"]
        return r

    def dict(self) -> dict:
        return asdict(self)


class PreviewAimant(Preview):
    """`Preview` + grille, repères et aimantation. `aide` : ReglagesAide ; `px_par_mm()` : pixels de carte par millimètre (fourni par la fenêtre)."""

    multiChanged = Signal(list)                     # éléments ajoutés à la sélection (Maj + clic), sans l'élément principal

    def __init__(self, aide: ReglagesAide, px_par_mm, parent=None):
        super().__init__(parent)
        self.aide, self.px_par_mm = aide, px_par_mm
        self.multi: list[str] = []
        self.guides: tuple[list, list] = ([], [])
        self.lies: list[str] = []                   # éléments liés à l'élément sélectionné (cadre en pointillés)
        self.solo = False                           # Ctrl pendant le glissement : l'élément bouge sans ses éléments liés

    def pas_px(self) -> float:
        return aim.pas_en_px(self.aide.pas, self.aide.unite, self.px_par_mm())

    # ------------------------------------------------------------------ aimantation
    def _retrait_securite(self) -> float:
        return self.aide.securite_mm * self.px_par_mm() if self.aide.securite else 0.0

    def _reperes(self, cle):
        W, H = self.size_card
        xs, ys = [], []
        if self.aide.reperes:
            autres = [alignement.boite(i["cx"], i["cy"], i["w"], i["h"], i["rot"]) for i in self.items if i["key"] != cle]
            for source in (aim.reperes_carte(W, H), aim.reperes_boites(autres)):
                xs, ys = xs + source[0], ys + source[1]
        if self.aide.securite:
            sx, sy = aim.reperes_securite(W, H, self._retrait_securite())
            xs, ys = xs + sx, ys + sy
        return xs, ys

    def _ajuster(self, out, mode, e):
        self.guides = ([], [])
        self.solo = bool(e is not None and e.modifiers() & Qt.ControlModifier)
        a = self.aide
        if mode == "rotate" or not (a.reperes or a.aimanter or a.securite) or (e is not None and e.modifiers() & Qt.AltModifier):
            return out
        seuil = SEUIL_ECRAN / self._geom_dessin()[0]
        grille = self.pas_px() if a.aimanter else 0.0
        xs, ys = self._reperes(self._drag["key"] if self._drag else None)
        if mode == "move":
            bx, by, bw, bh = alignement.boite(out["cx"], out["cy"], out["w"], out["h"], out["rot"])
            dx, gx = aim.aimanter_axe(aim.trois(bx, bw), xs, seuil, grille)
            dy, gy = aim.aimanter_axe(aim.trois(by, bh), ys, seuil, grille)
            out["cx"] += dx
            out["cy"] += dy
        elif not self._drag["g0"]["uniform"] and not out["rot"]:
            dx, gx = self._bord(out, mode[0], "cx", "w", xs, seuil, grille)
            dy, gy = self._bord(out, mode[1], "cy", "h", ys, seuil, grille)
        else:
            return out
        self.guides = (gx, gy)
        return out

    @staticmethod
    def _bord(out, sens, centre, taille, cibles, seuil, grille):
        """Aimante le bord tiré d'une poignée (sens -1 / +1 sur l'axe ; 0 = ce côté n'est pas touché)."""
        if not sens:
            return 0.0, []
        d, guides = aim.aimanter_axe([out[centre] + sens * out[taille] / 2], cibles, seuil, grille)
        nouvelle = max(10.0, out[taille] + sens * d)
        out[centre] += sens * (nouvelle - out[taille]) / 2
        out[taille] = nouvelle
        return d, guides

    # ------------------------------------------------------------------ clavier, souris
    def keyPressEvent(self, e):
        fleches = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}
        if self.aide.aimanter and e.modifiers() & Qt.ShiftModifier and e.key() in fleches:
            sx, sy = fleches[e.key()]
            self.nudged.emit(sx * self.pas_px(), sy * self.pas_px())                      # Maj + flèche : un pas de grille
            return
        super().keyPressEvent(e)

    def basculer_multi(self, cle: str) -> None:
        """Ajoute ou retire un élément de la sélection multiple (l'élément principal n'en fait pas partie)."""
        if cle and cle != self.sel:
            self.multi = [k for k in self.multi if k != cle] if cle in self.multi else self.multi + [cle]
            self.multiChanged.emit(list(self.multi))
            self.update()

    def mousePressEvent(self, e):
        """Maj + clic sur un élément : l'ajoute à la sélection (ou l'en retire) sans lancer de déplacement. Un clic simple la remet à un seul élément."""
        if e.button() == Qt.LeftButton and e.modifiers() & Qt.ShiftModifier:
            p = self._to_card(e.position())
            poignee = self.item(self.sel) and not self.locks.get(self.sel, False) and self._hit_handle(self.item(self.sel), p)
            cle = None if poignee else self._hit_item(p)
            if cle:
                self.setFocus()
                if not self.sel:
                    self.sel = cle
                    self.selected.emit(cle)
                else:
                    self.basculer_multi(cle)
                return
        if self.multi:
            self.multi = []
            self.multiChanged.emit([])
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if self.guides != ([], []):
            self.guides = ([], [])
            self.update()

    # ------------------------------------------------------------------ dessin
    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.img or not (self.aide.grille or self.aide.securite or self.guides != ([], []) or self.lies or self.multi):
            return
        s, ox, oy = self._geom_dessin()
        W, H = self.size_card
        p = QPainter(self)
        self._cadres_lies(p, s, ox, oy)
        self._cadres_multi(p, s, ox, oy)
        p.setClipRect(QRectF(ox, oy, W * s, H * s))
        if self.aide.grille:
            self._grille(p, s, ox, oy, W, H)
        if self.aide.securite:
            r = self._retrait_securite()
            p.setPen(QPen(COULEUR_SECURITE, 1.2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(ox + r * s, oy + r * s, (W - 2 * r) * s, (H - 2 * r) * s))
        p.setPen(QPen(COULEUR_REPERE, 1.0))
        for x in self.guides[0]:
            p.drawLine(round(ox + x * s), round(oy), round(ox + x * s), round(oy + H * s))
        for y in self.guides[1]:
            p.drawLine(round(ox), round(oy + y * s), round(ox + W * s), round(oy + y * s))
        p.end()

    def _cadres_lies(self, p, s, ox, oy):
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(COULEUR_LIEN, 1.4, Qt.DotLine))
        for cle in self.lies:
            it = self.item(cle)
            if it:
                p.save()
                p.translate(ox + it["cx"] * s, oy + it["cy"] * s)
                p.rotate(it["rot"])
                p.drawRect(QRectF(-it["w"] * s / 2, -it["h"] * s / 2, it["w"] * s, it["h"] * s))
                p.restore()

    def _cadres_multi(self, p, s, ox, oy):
        """Éléments de la sélection multiple : cadre bleu plein, numéroté (l'élément principal est le numéro 1)."""
        p.setRenderHint(QPainter.Antialiasing)
        for n, cle in enumerate(self.multi, 2):
            it = self.item(cle)
            if it:
                p.save()
                p.translate(ox + it["cx"] * s, oy + it["cy"] * s)
                p.rotate(it["rot"])
                r = QRectF(-it["w"] * s / 2, -it["h"] * s / 2, it["w"] * s, it["h"] * s)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(COULEUR_MULTI, 1.8))
                p.drawRect(r)
                p.setPen(Qt.NoPen)
                p.setBrush(COULEUR_MULTI)
                p.drawRoundedRect(QRectF(r.left(), r.top(), 18, 16), 3, 3)
                p.setPen(QColor("#10161f"))
                p.drawText(QRectF(r.left(), r.top(), 18, 16), Qt.AlignCenter, str(n))
                p.restore()

    def _grille(self, p, s, ox, oy, W, H):
        pas = self.pas_px()
        pas *= max(1, math.ceil(ESPACEMENT_MIN_ECRAN / (pas * s)))                     # trop serrée : une ligne sur n
        for axe, longueur in ((0, W), (1, H)):
            for i, v in enumerate(aim.lignes_grille(pas, longueur)):
                c = QColor(COULEUR_GRILLE)
                c.setAlpha(95 if i % 5 == 0 else 45)
                p.setPen(QPen(c, 1.0))
                if axe == 0:
                    p.drawLine(round(ox + v * s), round(oy), round(ox + v * s), round(oy + H * s))
                else:
                    p.drawLine(round(ox), round(oy + v * s), round(ox + W * s), round(oy + v * s))


class BarreAide(QWidget):
    """Barre au-dessus de l'aperçu : Grille, Aimanter, Repères, Zone de sécurité, pas (px ou mm, conversion en direct)."""
    changed = Signal()

    def __init__(self, aide: ReglagesAide, px_par_mm, parent=None):
        super().__init__(parent)
        self.aide, self.px_par_mm = aide, px_par_mm
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 4, 6, 0)
        self.c_grille = self._case(lay, tr("Grille"), "grille", tr("Affiche une grille sur l'aperçu (jamais dans l'export)."))
        self.c_aimanter = self._case(lay, tr("Aimanter"), "aimanter", tr("Les éléments se calent sur la grille quand on les déplace ou les redimensionne. Alt suspend l'aimantation pendant un geste ; Maj + flèche déplace d'un pas."))
        self.sp_pas = QDoubleSpinBox()
        self.sp_pas.setRange(0.1, 500)
        self.sp_pas.setToolTip(tr("Pas de la grille"))
        self.sp_pas.valueChanged.connect(self._pas_change)
        self.cb_unite = QComboBox()
        self.cb_unite.addItem(tr("mm"), "mm")
        self.cb_unite.addItem(tr("px"), "px")
        self.cb_unite.setToolTip(tr("Unité du pas (1 mm = {n} px sur ce format)", n=round(self.px_par_mm(), 2)))
        self.cb_unite.currentIndexChanged.connect(self._unite_change)
        lay.addWidget(QLabel(tr("Pas")))
        lay.addWidget(self.sp_pas)
        lay.addWidget(self.cb_unite)
        lay.addSpacing(10)
        self.c_reperes = self._case(lay, tr("Repères"), "reperes", tr("Les éléments se calent sur les bords et le milieu de la carte et des autres éléments, avec un trait de repère. Alt suspend l'aimantation."))
        self.c_securite = self._case(lay, tr("Zone de sécurité"), "securite", tr("Affiche un cadre en retrait des bords de la carte et s'y aimante."))
        self.sp_secu = QDoubleSpinBox()
        self.sp_secu.setRange(0.5, 50)
        self.sp_secu.setSuffix(" " + tr("mm"))
        self.sp_secu.valueChanged.connect(self._secu_change)
        lay.addWidget(self.sp_secu)
        lay.addStretch(1)
        self.charger()

    def _case(self, lay, texte, nom, aide):
        c = QCheckBox(texte)
        c.setToolTip(aide)
        c.toggled.connect(lambda on, n=nom: self._regler(n, on))
        lay.addWidget(c)
        return c

    def _regler(self, nom, valeur):
        setattr(self.aide, nom, valeur)
        self.changed.emit()

    def charger(self) -> None:
        a = self.aide
        tous = (self.c_grille, self.c_aimanter, self.c_reperes, self.c_securite, self.sp_pas, self.sp_secu, self.cb_unite)
        for w in tous:
            w.blockSignals(True)
        for w, v in ((self.c_grille, a.grille), (self.c_aimanter, a.aimanter), (self.c_reperes, a.reperes), (self.c_securite, a.securite)):
            w.setChecked(v)
        self.sp_pas.setDecimals(2 if a.unite == "mm" else 1)
        self.sp_pas.setValue(a.pas)
        self.sp_secu.setValue(a.securite_mm)
        self.cb_unite.setCurrentIndex(self.cb_unite.findData(a.unite))
        for w in tous:
            w.blockSignals(False)

    def _pas_change(self, v):
        self.aide.pas = float(v)
        self.changed.emit()

    def _secu_change(self, v):
        self.aide.securite_mm = float(v)
        self.changed.emit()

    def _unite_change(self, _i):
        """Passer de mm à px (ou l'inverse) garde le même pas réel : la grille ne bouge pas à l'écran."""
        nouvelle = self.cb_unite.currentData()
        if nouvelle != self.aide.unite:
            px = aim.pas_en_px(self.aide.pas, self.aide.unite, self.px_par_mm())
            self.aide.unite = nouvelle
            self.aide.pas = round(px / self.px_par_mm(), 2) if nouvelle == "mm" else round(px, 1)
        self.charger()
        self.changed.emit()
