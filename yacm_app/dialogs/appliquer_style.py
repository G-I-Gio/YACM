"""Appliquer un style à d'autres cartes."""
from __future__ import annotations


from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QRadioButton, QVBoxLayout

from yacm_engine.i18n import dname, tr
from ..couleurs_ui import AVERTISSEMENT

from ..workspace import CATEGORIES


# --- appliquer un style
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
        usable = data.usable_styles(card)
        order = [("Variantes de ce type", [x for x in usable if data.styles[x].get("variante")]),
                 ("Styles de cette variante", [x for x in usable if data.styles[x].get("variante_de")]),
                 ("Styles de ce type", [x for x in usable if data.styles[x].get("type") and not data.styles[x].get("variante")]),
                 ("Styles du pack", [x for x in usable if not data.styles[x].get("type") and not data.styles[x].get("variante_de")]),
                 ("Autres types (change le type de la carte)", data.other_variants(card))]
        for label, ids in order:
            for sid in ids:
                st = data.styles[sid]
                pre = f"{dname(data.types[st['type']])} — " if label.startswith("Autres") else ""
                self.cb.addItem(f"{tr(label)} · {pre}{dname(st)}" + (tr("   (à vous)") if st.get("_origine") == "USERDATA" else ""), sid)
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
        self.warn.setStyleSheet(f"color:{AVERTISSEMENT};")
        lay.addWidget(self.warn)
        lay.addSpacing(6)
        diffs = data.style_diff(card, origin.get("id"))
        self.checks: dict[str, QCheckBox] = {}
        self._warn_labels: dict[str, QLabel] = {}
        self._diffs = diffs
        for cid, label in CATEGORIES:
            r = QHBoxLayout()
            chk = QCheckBox(tr(label))
            chk.setChecked(True)
            self.checks[cid] = chk
            r.addWidget(chk)
            if diffs.get(cid):
                w = QLabel()
                w.setStyleSheet(f"color:{AVERTISSEMENT};")
                w.setToolTip(tr("Modifiés dans cette carte :") + "\n• " + "\n• ".join(data.path_label(card.get("type"), p) for p in diffs[cid]))
                self._warn_labels[cid] = w
                r.addWidget(w)
            r.addStretch(1)
            lay.addLayout(r)
        lay.addSpacing(8)
        self.r_keep = QRadioButton(tr("Conserver mes éléments modifiés (recommandé)"))
        self.r_keep.setChecked(True)
        self.r_reset = QRadioButton(tr("Tout réinitialiser, y compris mes modifications"))
        lay.addWidget(self.r_keep)
        lay.addWidget(self.r_reset)
        self.chk_objets = QCheckBox(tr("Conserver mes objets (images et encarts ajoutés)"))
        self.chk_objets.setChecked(True)
        self.chk_objets.setContentsMargins(24, 0, 0, 0)
        self.n_objets = len(card.get("objets") or [])
        self.chk_objets.setVisible(self.n_objets > 0)
        lay.addWidget(self.chk_objets)
        self.r_reset.toggled.connect(self.chk_objets.setEnabled)
        self.chk_objets.setEnabled(False)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setObjectName("muted")
        lay.addWidget(self.note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(tr("Appliquer"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.r_keep.toggled.connect(lambda *_: (self._note(), self._warnings()))
        self._warnings()
        self._type_changed()

    def _warnings(self):
        """À côté de chaque catégorie : ce qui arrivera aux éléments que vous avez modifiés."""
        for cid, w in self._warn_labels.items():
            items = self._diffs.get(cid) or []
            forced = [a for a in items if a.startswith("@")]         # ordre et verrous : toujours remis au style
            others = [a for a in items if not a.startswith("@")]
            over = items if self.r_reset.isChecked() else forced
            kept = [] if self.r_reset.isChecked() else others
            parts = []
            if over:
                parts.append(tr("⚠  {n} élément(s) modifié(s) seront remis au style", n=len(over)))
            if kept:
                parts.append(tr("{n} élément(s) modifié(s) conservés", n=len(kept)))
            w.setText("  ·  ".join(parts))

    def changes_type(self) -> bool:
        t = self.data.style_type(self.cb.currentData())
        return t is not None and t != self.card.get("type")

    def _type_changed(self):
        ch = self.changes_type()
        if ch:
            tid = self.data.style_type(self.cb.currentData())
            t = self.data.types.get(tid, {})
            self.warn.setText(tr("⚠  Changement de type de carte : la carte devient « {nom} ». Cochez ci-dessous ce qui vient du nouveau style.", nom=dname(t) if t else tid))
        self.warn.setVisible(ch)
        self._note()

    def _note(self):
        if self.r_reset.isChecked():
            self.note.setText(tr("« Tout réinitialiser » remet aussi les textes, les données (restriction, niveau…), l'ordre et les verrous des calques à ceux du style. Vos objets ne sont retirés que si vous décochez « Conserver mes objets ».") if self.n_objets
                              else tr("« Tout réinitialiser » remet aussi les textes, les données (restriction, niveau…), l'ordre et les verrous des calques à ceux du style."))
        else:
            self.note.setText(tr("Les textes, l'illustration et vos objets libres ne sont jamais modifiés.") if not self.changes_type()
                              else tr("Textes, objets libres et données sont conservés sauf avec « Tout réinitialiser » (les textes sont alors remis à neuf ; vos objets libres restent)."))

    def result_values(self):
        return (self.cb.currentData(), {c for c, k in self.checks.items() if k.isChecked()}, self.r_reset.isChecked())

    def keep_objects(self) -> bool:
        return not self.r_reset.isChecked() or self.chk_objets.isChecked() or not self.n_objets
