"""Onglets Contenu et Style générés depuis les manifestes des modules du type de carte.

Chaque champ / réglage déclaré par un module devient un widget « FW » :

    fw.widget        QWidget à placer dans la section
    fw.element       clé d'élément qui pilote sa visibilité (« non » = masqué)
    fw.load(card)    remplit le widget depuis la carte (appelé pendant sync_ui)
    fw.apply(card)   écrit le widget dans la carte (appelé quand l'utilisateur modifie)
    fw.set_states(el)  reçoit les états des éléments {clé: oui|option|non}

Les modules peuvent fournir leurs propres widgets (ui.py : fonction `creer(nom, ctx)`).
"""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from .i18n import tr
from .modules import fill, get_path, set_path
from .widgets import FontCombo, PeintureButton, RichEdit, Section, _row, _spin

from .i18n import N_

STYLE_SECTIONS = {"fond": N_("Fond"), "case_image": N_("Fond"), "peinture": N_("Couleurs et dégradés"), "police": N_("Polices"),
                  "taille_auto": N_("Tailles du texte")}
STYLE_ORDER = [N_("Fond"), N_("Couleurs et dégradés"), N_("Polices"), N_("Tailles du texte")]


class UiCtx:
    """Ce qu'un widget reçoit à sa création."""

    def __init__(self, panels, inst, module, spec):
        self.panels, self.win, self.data = panels, panels.win, panels.win.data
        self.inst, self.module, self.spec = inst, module, spec
        self.id = inst["id"]
        self.params = self.data.params_of(panels.type_id, inst["id"])
        self.nom = inst.get("nom") or module.nom
        self.type_id = panels.type_id

    def libelle(self) -> str:
        lib = self.spec.get("libelle", "{nom}")
        return tr(self.nom) if lib == "{nom}" else tr(lib.replace("{nom}", tr(self.nom)))

    def path(self, key: str = "lie", defaut: str | None = None) -> str | None:
        p = self.spec.get(key, defaut)
        return fill(p, self.id) if p else None

    def edited(self, fw, commit_key: str | None = None):
        self.panels.edited(fw, commit_key)


class FW:
    """Base des widgets générés. Les sous-classes (et les widgets perso des modules) redéfinissent load / apply."""

    def __init__(self, ctx: UiCtx):
        self.ctx = ctx
        self.widget: QWidget | None = None
        self.element: str = ctx.spec.get("element") or ctx.id
        self.visible = True
        self.own_label: QLabel | None = None

    # -- à redéfinir
    def load(self, card: dict) -> None: ...
    def apply(self, card: dict) -> None: ...

    def set_states(self, el: dict) -> None:
        self.visible = el.get(self.element, "oui") != "non"
        for w in (self.widget, self.own_label):
            if w is not None:
                w.setVisible(self.visible)

    def show_sizes(self, sizes: dict) -> None: ...

    # -- utilitaires
    def get(self, card, defaut=None):
        return get_path(card, self.ctx.path(), defaut)

    def put(self, card, value):
        set_path(card, self.ctx.path(), value)


# --------------------------------------------------------------------------- champs de contenu
class Ligne(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.widget = QLineEdit()
        self.widget.textChanged.connect(lambda *_: ctx.edited(self, "txt"))
        self.own_label = QLabel(ctx.libelle())
        self.own_label.setObjectName("fieldLabel")

    def load(self, card):
        self.widget.setText(str(self.get(card, "")))

    def apply(self, card):
        self.put(card, self.widget.text())


class Multiligne(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.edit = QPlainTextEdit()
        self.edit.setFixedHeight(66)
        self.edit.textChanged.connect(lambda *_: ctx.edited(self, "txt"))
        self.own_label = QLabel(ctx.libelle())
        self.own_label.setObjectName("fieldLabel")
        self.widget = QWidget()
        lay = QVBoxLayout(self.widget)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(self.edit)
        if ctx.spec.get("mentions"):
            btn = QPushButton(tr("Mentions prédéfinies  ▾"))
            btn.clicked.connect(lambda: ctx.win._mentions_menu(self.edit, btn))
            lay.addWidget(btn)

    def load(self, card):
        self.edit.setPlainText(str(self.get(card, "")))

    def apply(self, card):
        self.put(card, self.edit.toPlainText())


class Riche(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.widget = RichEdit(True, False, int(ctx.spec.get("hauteur", 100)))
        if ctx.spec.get("indice"):
            self.widget.hint.setText(tr(ctx.spec["indice"]))
        self.widget.changed.connect(lambda: ctx.edited(self, "txt"))
        self.own_label = QLabel(ctx.libelle())
        self.own_label.setObjectName("fieldLabel")

    def _base(self, key, defaut):
        v = self.ctx.spec.get(key, defaut)
        return bool(self.ctx.params.get(v, defaut)) if isinstance(v, str) else bool(v)

    def load(self, card):
        self.widget.set_base(self._base("base_gras", True), self._base("base_italique", False))
        self.widget.set_markup(str(self.get(card, "")))

    def apply(self, card):
        self.put(card, self.widget.markup())


class Nombre(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.spin = QSpinBox()
        self.spin.setRange(int(ctx.spec.get("min", 0)), int(ctx.spec.get("max", 100)))
        self.spin.setKeyboardTracking(False)
        self.spin.valueChanged.connect(lambda *_: ctx.edited(self, "nombre:" + ctx.id))
        self.widget = _row(QLabel(ctx.libelle()), None, self.spin)

    def load(self, card):
        self.spin.blockSignals(True)
        self.spin.setValue(int(self.get(card, self.spin.minimum())))
        self.spin.blockSignals(False)

    def apply(self, card):
        self.put(card, self.spin.value())


class Choix(FW):
    """Liste déroulante : options = params.options (valeur + libelle), ou spec.options. Valeur stockée = `valeur`."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.combo = QComboBox()
        opts = ctx.spec.get("options") or ctx.params.get("options") or []
        for o in opts:
            self.combo.addItem(tr(str(o.get("libelle", o["valeur"]))), o["valeur"])
        self._defaut = ctx.spec.get("defaut", ctx.params.get("defaut", opts[0]["valeur"] if opts else None))
        self.combo.currentIndexChanged.connect(lambda *_: ctx.edited(self, "choix:" + ctx.id))
        self.widget = _row(QLabel(ctx.libelle()), None, self.combo)

    def load(self, card):
        v = self.get(card, self._defaut)
        i = max(0, self.combo.findData(v))
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(i)
        self.combo.blockSignals(False)

    def apply(self, card):
        self.put(card, self.combo.currentData())


class Case(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.widget = QCheckBox(ctx.libelle())
        self.widget.toggled.connect(lambda *_: ctx.edited(self))

    def load(self, card):
        self.widget.setChecked(bool(self.get(card, False)))

    def apply(self, card):
        self.put(card, self.widget.isChecked())


class LigneOption(FW):
    """Case « afficher » (état de l'élément) + champ de texte à droite — ex. la pastille d'or."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.chk = QCheckBox(ctx.libelle())
        self.edit = QLineEdit()
        self.edit.setMaximumWidth(110)
        self.chk.toggled.connect(lambda *_: (self._enable(), ctx.edited(self, "txt")))
        self.edit.textChanged.connect(lambda *_: ctx.edited(self, "txt"))
        self.widget = _row(self.chk, None, self.edit)
        sp = ctx.data.element_specs(ctx.type_id).get(self.element) or {}
        self._actif, self._actif_def = sp.get("actif"), bool(sp.get("actif_defaut", False))

    def _enable(self):
        self.edit.setEnabled(self.chk.isChecked())

    def load(self, card):
        self.chk.setChecked(bool(get_path(card, self._actif, self._actif_def)) if self._actif else True)
        self.edit.setText(str(self.get(card, "")))
        self._enable()

    def apply(self, card):
        if self._actif:
            set_path(card, self._actif, self.chk.isChecked())
        self.put(card, self.edit.text())

    def set_states(self, el):
        st = el.get(self.element, "oui")
        self.visible = st != "non"
        self.widget.setVisible(self.visible)
        self.chk.setVisible(st == "option")
        if st == "oui":
            self.chk.setChecked(True)
            self._enable()


# --------------------------------------------------------------------------- réglages de style
class Peinture(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self._v = None
        self.btn = PeintureButton(ctx.data)
        self.btn.changed.connect(self._changed)
        self.widget = _row(ctx.libelle(), None, self.btn)

    def _changed(self, v):
        self._v = v
        self.ctx.edited(self, "paint:" + self.ctx.id)

    def load(self, card):
        self._v = self.get(card)
        self.btn.set_value(self._v)

    def apply(self, card):
        self.put(card, self._v)


class Police(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self._v = "Garamond"
        self.combo = FontCombo(ctx.data)
        self.combo.changed.connect(self._changed)
        self.widget = _row(ctx.libelle(), None, self.combo)

    def _changed(self, fam):
        self._v = fam
        self.ctx.edited(self, "font:" + self.ctx.id)

    def load(self, card):
        self._v = self.get(card, "Garamond")
        self.combo.set_family(self._v)

    def apply(self, card):
        self.put(card, self._v)


class TailleAuto(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.chk = QCheckBox(tr("{label} — auto", label=ctx.libelle()))
        self.chk.setChecked(True)
        self.spin = _spin(8, 200, tr(" px"))
        self.spin.setEnabled(False)
        self.chk.toggled.connect(self._toggled)
        self.spin.valueChanged.connect(lambda *_: None if self.chk.isChecked() else ctx.edited(self, "size:" + ctx.id))
        self.widget = _row(self.chk, None, self.spin)

    def _toggled(self, auto):
        self.spin.setEnabled(not auto)
        self.ctx.edited(self, None)

    def load(self, card):
        v = self.get(card)
        self.chk.blockSignals(True)
        self.chk.setChecked(v is None)
        self.chk.blockSignals(False)
        self.spin.setEnabled(v is not None)
        self.spin.blockSignals(True)
        self.spin.setValue(v or 50)
        self.spin.blockSignals(False)

    def apply(self, card):
        self.put(card, None if self.chk.isChecked() else self.spin.value())

    def show_sizes(self, sizes):
        key = self.ctx.path().split(".")[-1]
        if self.chk.isChecked() and key in sizes:
            self.spin.blockSignals(True)
            self.spin.setValue(int(sizes[key]))
            self.spin.blockSignals(False)


class CaseImage(FW):
    """Case qui active / retire une image (valeur par défaut prise dans apparence_defaut du type)."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.widget = QCheckBox(ctx.libelle())
        self.widget.toggled.connect(lambda *_: ctx.edited(self))

    def load(self, card):
        self.widget.setChecked(bool(self.get(card)))

    def apply(self, card):
        tail = self.ctx.path().removeprefix("apparence.")
        defaut = get_path(self.ctx.data.type_of(self.ctx.type_id).get("apparence_defaut", {}), tail, "FONDS/bordures.png")
        self.put(card, defaut if self.widget.isChecked() else None)

    def set_states(self, el):
        st = el.get(self.element, "oui")
        self.visible = st == "option"
        self.widget.setVisible(self.visible)


BUILTIN = {"ligne": Ligne, "multiligne": Multiligne, "riche": Riche, "nombre": Nombre, "choix": Choix, "case": Case,
           "ligne_option": LigneOption, "pastille": LigneOption, "peinture": Peinture, "police": Police,
           "taille_auto": TailleAuto, "case_image": CaseImage}


# --------------------------------------------------------------------------- panneaux
class Panels:
    """Construit / met à jour les onglets Contenu et Style pour le type de carte courant."""

    def __init__(self, win, content_layout: QVBoxLayout, style_layout: QVBoxLayout):
        self.win = win
        self.content_layout, self.style_layout = content_layout, style_layout
        self.type_id = None
        self.fws: list[FW] = []
        self.sections: list[tuple[QWidget, list[FW]]] = []
        self._built: list[QWidget] = []

    def _clear(self):
        for w in self._built:
            w.setParent(None)
            w.deleteLater()
        self._built, self.fws, self.sections = [], [], []

    def _make(self, inst, module, spec, kind):
        ctx = UiCtx(self, inst, module, spec)
        w = spec.get("widget", "ligne")
        if w == "perso":
            ui = module.ui_module()
            fn = getattr(ui, "creer", None) if ui else None
            if fn is None:
                return None
            return fn(spec.get("perso", spec["cle"]), ctx)
        cls = BUILTIN.get(w)
        if cls is None and w == "fond":
            ui = module.ui_module()
            fn = getattr(ui, "creer", None) if ui else None
            return fn("fond", ctx) if fn else None
        return cls(ctx) if cls else None

    def rebuild(self, type_id: str):
        self._clear()
        self.type_id = type_id
        data = self.win.data
        insts = data.instances(type_id)
        order = sorted(enumerate(insts), key=lambda ix: (ix[1].get("ordre", 100 + ix[0]), ix[0]))
        # --- contenu
        secs: dict[str, tuple[Section, list[FW]]] = {}
        for _i, inst in order:
            mod = data.modules.get(inst["module"])
            if not mod:
                continue
            over = inst.get("champ_ui") or {}
            for ch in mod.champs():
                spec = {**ch, **(over.get(ch["cle"]) or {})}
                fw = self._make(inst, mod, spec, "champ")
                if fw is None:
                    continue
                fw.kind = "champ"
                title = inst["section"] if "section" in inst else inst.get("nom") or mod.nom
                if title == "":
                    self.content_layout.addWidget(fw.widget)
                    self._built.append(fw.widget)
                    self.sections.append((fw.widget, [fw]))
                else:
                    if title not in secs:
                        sec = Section(tr(title))
                        self.content_layout.addWidget(sec)
                        self._built.append(sec)
                        secs[title] = (sec, [])
                        self.sections.append((sec, secs[title][1]))
                    sec, lst = secs[title]
                    if fw.own_label is not None:
                        sec.add(fw.own_label)
                    sec.add(fw.widget)
                    lst.append(fw)
                self.fws.append(fw)
        # --- style
        ssec: dict[str, tuple[Section, list[FW]]] = {}
        specs = []
        for _i, inst in order:
            mod = data.modules.get(inst["module"])
            if mod:
                for st in mod.styles():
                    specs.append((inst, mod, st))
        pending = []
        for inst, mod, st in specs:
            fw = self._make(inst, mod, st, "style")
            if fw is None:
                continue
            fw.kind = "style"
            title = st.get("section") or STYLE_SECTIONS.get(st["widget"]) or st.get("libelle", mod.nom)
            pending.append((title, fw))
        seen = []
        for t, _fw in pending:
            if t not in seen:
                seen.append(t)
        titles = [t for t in seen if t == STYLE_ORDER[0]] + [t for t in seen if t not in STYLE_ORDER] \
            + [t for t in STYLE_ORDER[1:] if t in seen]
        for title in titles:
            sec = Section(tr(title))
            self.style_layout.addWidget(sec)
            self._built.append(sec)
            lst = []
            self.sections.append((sec, lst))
            for t, fw in pending:
                if t == title:
                    sec.add(fw.widget)
                    lst.append(fw)
                    self.fws.append(fw)

    # -- état <-> cartes
    def load(self, card: dict):
        el = self.win.data.elements(card)
        for fw in self.fws:
            fw.load(card)
        self.apply_states(el)

    def apply_states(self, el: dict):
        for fw in self.fws:
            fw.set_states(el)
        for sec, lst in self.sections:
            sec.setVisible(any(f.visible for f in lst))

    def edited(self, fw: FW, commit_key: str | None):
        win = self.win
        if win._loading:
            return
        fw.apply(win.card)
        win.commit(commit_key)
        win.refresh_layers()
        win._update_style_label()

    def show_sizes(self, sizes: dict):
        for fw in self.fws:
            fw.show_sizes(sizes)
