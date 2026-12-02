"""Éditeur de la restriction de classe : case, pastilles de classes, mode d'affichage, fin de phrase / texte libre."""
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QToolButton, QVBoxLayout, QWidget

from yacm_app.interface import FW
from yacm_engine.i18n import dname, tr


class Restriction(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        d = ctx.data
        self.widget = QWidget()
        v = QVBoxLayout(self.widget)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        self.chk = QCheckBox(tr("Afficher l'encadré de restriction"))
        self.chk.toggled.connect(self._edited)
        v.addWidget(self.chk)
        self.chips: dict[str, QToolButton] = {}
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        for c in d.classes:
            b = QToolButton(text=c["initiale"])
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setToolTip(dname(c))
            b.toggled.connect(self._edited)
            row.addWidget(b)
            self.chips[c["id"]] = b
        row.addStretch(1)
        w = QWidget()
        w.setLayout(row)
        v.addWidget(w)
        self.cb = QComboBox()
        self.cb.addItem(tr("Initiales  (B-E-N-S)"), "initiales")
        self.cb.addItem(tr("Noms complets  (Barbare, Elfe…)"), "noms")
        self.cb.addItem(tr("Texte libre"), "libre")
        self.cb.currentIndexChanged.connect(self._edited)
        v.addWidget(self._lab(tr("Affichage")))
        v.addWidget(self.cb)
        self.f_suffixe = QLineEdit()
        self.f_suffixe.textChanged.connect(self._edited)
        self.lbl_suffixe = self._lab(tr("Fin de phrase"))
        v.addWidget(self.lbl_suffixe)
        v.addWidget(self.f_suffixe)
        self.f_libre = QLineEdit()
        self.f_libre.textChanged.connect(self._edited)
        v.addWidget(self.f_libre)
        self.preview = QLabel("")
        self.preview.setObjectName("muted")
        v.addWidget(self.preview)
        sp = d.element_specs(ctx.type_id).get(self.element) or {}
        self._actif = sp.get("actif")
        self._texte = ctx.node._load_py("rendu.py").texte_restriction

    @staticmethod
    def _lab(text):
        l = QLabel(text)
        l.setObjectName("fieldLabel")
        return l

    def _edited(self, *_):
        self.ctx.edited(self, "resa")

    def _enable(self, card):
        libre = self.cb.currentData() == "libre"
        for b in self.chips.values():
            b.setEnabled(not libre)
        self.f_libre.setVisible(libre)
        self.f_suffixe.setVisible(not libre)
        self.lbl_suffixe.setVisible(not libre)
        self.preview.setText(tr("Texte affiché : {t}", t=self._texte(self.get(card, {}) or {}, self.ctx.data.classes) or "—"))

    def load(self, card):
        r = self.get(card, {}) or {}
        self.chk.setChecked(bool(self.ctx.data.val(card, self._actif, False)) if self._actif else True)
        for cid, b in self.chips.items():
            b.setChecked(cid in r.get("classes", []))
        mode = "libre" if r.get("mode") == "libre" else r.get("affichage", "initiales")
        self.cb.setCurrentIndex(max(0, self.cb.findData(mode)))
        self.f_suffixe.setText(r.get("suffixe", " Uniquement"))
        self.f_libre.setText(r.get("libre", ""))
        self._enable(card)

    def apply(self, card):
        r = self.get(card, None)
        if not isinstance(r, dict):
            r = {}
        r["classes"] = [cid for cid, b in self.chips.items() if b.isChecked()]
        v = self.cb.currentData()
        r["mode"] = "libre" if v == "libre" else "classes"
        if v != "libre":
            r["affichage"] = v
        r["suffixe"] = self.f_suffixe.text()
        r["libre"] = self.f_libre.text()
        self.put(card, r)
        if self._actif:
            self.ctx.data.setval(card, self._actif, self.chk.isChecked())
        self._enable(card)

    def set_states(self, el):
        st = el.get(self.element, "oui")
        self.visible = st != "non"
        self.widget.setVisible(self.visible)
        self.chk.setVisible(st == "option")
        if st == "oui":
            self.chk.setChecked(True)


def creer(nom, ctx):
    return Restriction(ctx)
