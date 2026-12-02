"""Réglage du bord blanc de la fenêtre « Export impression » : automatique (un nombre), symétrique (horizontal / vertical) ou manuel (chaque côté)."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QWidget

from yacm_engine import impression as imp
from yacm_engine.i18n import tr


def _spin(v, lo, hi, dec=1, suffixe=" mm"):
    s = QDoubleSpinBox()
    s.setDecimals(dec)
    s.setRange(lo, hi)
    s.setValue(v)
    s.setSuffix(suffixe)
    return s


class BordBlancMixin:
    """Partie « bord blanc » de `ImpressionDialog` : attend `self.pack`, `self.sp_w`, `self.sp_h`, `self.sp_fond` et `self.lbl_defo`."""

    def _section_bord(self, f2, cfg: dict, base: dict) -> None:
        """Les trois modes, leurs champs et la ligne « Bord réel »."""
        bb = base["bord_blanc_mm"]
        auto_mm = bb if isinstance(bb, (int, float)) else 0.0
        cotes = cfg.get("bord_cotes_mm") or (bb if isinstance(bb, list) else [auto_mm] * 4)
        self.cb_bord_mode = QComboBox()
        self.cb_bord_mode.addItem(tr("Automatique (proportions du visuel gardées)"), "auto")
        self.cb_bord_mode.addItem(tr("Symétrique (horizontal / vertical)"), "symetrique")
        self.cb_bord_mode.addItem(tr("Manuel (chaque côté)"), "manuel")
        self.cb_bord_mode.setCurrentIndex(max(0, self.cb_bord_mode.findData(cfg.get("bord_mode", "manuel" if isinstance(bb, list) else "auto"))))
        self.sp_bord = _spin(cfg.get("bord_blanc_mm", auto_mm), 0, 20)
        self.sp_bord.setToolTip(tr("Bord blanc minimum ajouté autour du visuel, dans la carte coupée. Le visuel n'est jamais déformé : le bord s'ajuste (plus épais sur l'axe où il reste de la place)."))
        r = QHBoxLayout()
        r.addWidget(self.cb_bord_mode, 1)
        r.addWidget(self.sp_bord)
        f2.addRow(tr("Bord blanc"), r)
        self.sp_cotes = [_spin(c, 0, 20) for c in cotes]
        self.row_cotes = self._rangee_bord(zip((tr("marge G"), tr("marge H"), tr("marge D"), tr("marge B")), self.sp_cotes),
                                           tr("Bord blanc de ce côté (gauche, haut, droite, bas). Le visuel est étiré dans le cadre restant : la déformation éventuelle est indiquée."))
        f2.addRow("", self.row_cotes)
        self.sp_hv = [_spin(c, 0, 20) for c in (cfg.get("bord_hv_mm") or [(cotes[0] + cotes[2]) / 2, (cotes[1] + cotes[3]) / 2])]
        self.row_hv = self._rangee_bord(zip((tr("gauche et droite"), tr("haut et bas")), self.sp_hv),
                                        tr("Même bord blanc des deux côtés. Le visuel est étiré dans le cadre restant : la déformation éventuelle est indiquée."))
        f2.addRow("", self.row_hv)
        self.lbl_bords = QLabel()
        self.lbl_bords.setStyleSheet("color:#8d8576;")
        self.lbl_bords.setWordWrap(True)
        f2.addRow("", self.lbl_bords)

    @staticmethod
    def _rangee_bord(champs, infobulle: str) -> QWidget:
        """Une ligne « libellé + valeur » pour chaque champ."""
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        for nom, sp in champs:
            sp.setToolTip(infobulle)
            lay.addWidget(QLabel(nom))
            lay.addWidget(sp)
        return w

    def _bord_mm(self):
        """Bord blanc demandé : un nombre (automatique) ou [gauche, haut, droite, bas] (manuel ; symétrique : gauche = droite, haut = bas)."""
        mode = self.cb_bord_mode.currentData()
        if mode == "symetrique":
            h, v = (sp.value() for sp in self.sp_hv)
            return [h, v, h, v]
        return [sp.value() for sp in self.sp_cotes] if mode == "manuel" else self.sp_bord.value()

    def _maj_bord(self) -> None:
        """Champs visibles selon le mode, bord réel et déformation éventuelle."""
        mode = self.cb_bord_mode.currentData()
        manuel = mode == "manuel"
        self.sp_bord.setVisible(mode == "auto")
        self.row_cotes.setVisible(manuel)
        self.row_hv.setVisible(mode == "symetrique")
        pl = imp.plan(self.pack.format, (self.sp_w.value(), self.sp_h.value()), self.sp_fond.value(), 300, self._bord_mm())
        g, h, d, b = pl["bords_mm"]
        self.lbl_bords.setText(tr("Bord réel : {g:.1f} mm à gauche et à droite, {h:.1f} mm en haut et en bas.", g=(g + d) / 2, h=(h + b) / 2) if (g or h) and abs(g - h) >= 0.1 and not manuel
                               else tr("Bord réel : gauche {g:.1f} · haut {h:.1f} · droite {d:.1f} · bas {b:.1f} mm.", g=g, h=h, d=d, b=b) if manuel and (g or h or d or b) else "")
        self.lbl_defo.setText(tr("Les proportions de la carte seront modifiées de {p:+.1f} % pour entrer dans cette taille.", p=pl["deformation"]) if abs(pl["deformation"]) >= 0.5 else "")

    def _bord_memo(self) -> dict:
        """Les réglages du bord blanc à mémoriser."""
        return {"bord_blanc_mm": self.sp_bord.value(), "bord_mode": self.cb_bord_mode.currentData(),
                "bord_cotes_mm": [sp.value() for sp in self.sp_cotes], "bord_hv_mm": [sp.value() for sp in self.sp_hv]}
