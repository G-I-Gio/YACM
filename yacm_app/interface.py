"""Onglets Contenu et Style générés depuis les nœuds du graphe du type de carte (yacm_engine.uimodel).

Chaque entrée exposée par un nœud (`expose` : contenu / style) devient un widget « FW ». Sa valeur est rangée dans la carte
à l'adresse « instance.entrée » (card["valeurs"]). Les widgets perso viennent du `ui.py` du nœud.

    fw.widget        QWidget à placer dans la section
    fw.element       clé d'élément qui pilote sa visibilité (« non » = masqué)
    fw.load(card)    remplit le widget depuis la carte (appelé pendant sync_ui)
    fw.apply(card)   écrit le widget dans la carte (appelé quand l'utilisateur modifie)
    fw.set_states(el)  reçoit les états des éléments {clé: oui|option|non}

Les modules peuvent fournir leurs propres widgets (ui.py : fonction `creer(nom, ctx)`).
"""
from __future__ import annotations

import copy, importlib

from PySide6.QtWidgets import (QCheckBox, QDoubleSpinBox, QHBoxLayout, QToolButton, QComboBox, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from yacm_engine.i18n import N_, tr
from .titres_style import libelle_champ
from . import champ_lie, widgets as _widgets
from .widgets import FontCombo, RichEdit, Section, SpinSur, _row, _spin
from .widgets_peinture import PeintureButton
from .marge_carte import MargeCarte
from .ligne_element import ligne_element, texte_resume
from .choix_collection import ChoixMasqueesMixin, bouton_gerer

STYLE_SECTIONS = {"fond": N_("Fond"), "case_actif": N_("Fond"), "case_image": N_("Fond"), "peinture": N_("Couleurs et dégradés"), "contour": N_("Couleurs et dégradés"), "police": N_("Polices"),
                  "taille_auto": N_("Tailles du texte"), "interligne_auto": N_("Interligne")}
STYLE_ORDER = [N_("Fond"), N_("Couleurs et dégradés"), N_("Polices"), N_("Tailles du texte"), N_("Interligne")]


class UiCtx:
    """Ce qu'un widget reçoit à sa création."""

    def __init__(self, panels, inst, spec):
        self.panels, self.win, self.data = panels, panels.win, panels.win.data
        self.inst, self.node, self.spec = inst, inst["node"], spec
        self.id = inst["id"]
        self.params = self.data.params_of(panels.type_id, inst["id"])
        self.nom = inst.get("nom") or self.node.nom
        self.type_id = panels.type_id
        self.defaut_police = self.data.pack.police_defaut
        _widgets.EDITOR_FONT[0] = self.defaut_police

    def libelle(self) -> str:
        return libelle_champ(self.win, self.spec, self.nom)

    def path(self, key: str = "lie", defaut: str | None = None) -> str | None:
        """Adresse « instance.entrée » de la valeur dans card["valeurs"]."""
        return self.spec.get(key, defaut)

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
    def maj_dependances(self, card: dict) -> None: ...         # appelé quand une valeur de la carte change : un champ peut en dépendre (voir `Ligne`)

    # -- utilitaires
    def get(self, card, defaut=None):
        return self.ctx.data.val(card, self.ctx.path(), defaut)

    def put(self, card, value):
        self.ctx.data.setval(card, self.ctx.path(), value)


# --------------------------------------------------------------------------- champs de contenu
class Ligne(FW):
    """Champ de texte. Avec `visible_si_libre: "<entrée>"` dans sa définition, il n'est affiché que si le choix de cette entrée (liste de textes du même élément) est un choix « texte libre »."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.widget = QLineEdit()
        self.widget.textChanged.connect(lambda *_: ctx.edited(self, "txt"))
        self.own_label = QLabel(ctx.libelle())
        self.own_label.setObjectName("fieldLabel")
        self._etat_ok = self._libre_ok = True

    def set_states(self, el):
        super().set_states(el)
        self._etat_ok = self.visible
        self._afficher()

    def maj_dependances(self, card):
        cle = self.ctx.spec.get("visible_si_libre")
        if cle:
            val = self.ctx.data.val(card, f"{self.ctx.id}.{cle}", None)
            opts = self.ctx.params.get("options") or []
            choisi = next((o for o in opts if str(o.get("valeur")) == str(val)), opts[0] if opts else {})
            self._libre_ok = bool(choisi.get("libre"))
            self._afficher()

    def _afficher(self):
        self.visible = self._etat_ok and self._libre_ok
        for w in (self.widget, self.own_label):
            w.setVisible(self.visible)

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
        self.spin = SpinSur(int(ctx.spec.get("min", 0)), int(ctx.spec.get("max", 100)))
        self.spin.setKeyboardTracking(False)
        self.spin.valueChanged.connect(lambda *_: ctx.edited(self, "nombre:" + ctx.id))
        self.widget = _row(QLabel(ctx.libelle()), None, self.spin)

    def load(self, card):
        self.spin.blockSignals(True)
        try:
            v = int(float(self.get(card, self.spin.minimum())))
        except (TypeError, ValueError):                       # valeur absente ou texte : la borne basse
            v = self.spin.minimum()
        self.spin.setValue(v)
        self.spin.blockSignals(False)

    def apply(self, card):
        self.put(card, self.spin.value())


class Info(FW):
    """Ligne grisée, sans saisie : un élément calculé (ex. valeurs lues dans une table d'après un autre élément)."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.widget = QLabel("⟲  " + ctx.libelle())
        self.widget.setObjectName("muted")
        self.widget.setWordWrap(True)
        self.widget.setEnabled(False)

    def load(self, card): ...
    def apply(self, card): ...


class Decimal(FW):
    """Nombre décimal (QDoubleSpinBox, 1 décimale). Spec : min, max, herite (même règle que « nombre »)."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.spin = QDoubleSpinBox()
        self.spin.setDecimals(1)
        self.spin.setSingleStep(0.5)
        self.spin.setRange(float(ctx.spec.get("min", 0)), float(ctx.spec.get("max", 100)))
        self.spin.setKeyboardTracking(False)
        self.spin.valueChanged.connect(lambda *_: ctx.edited(self, "decimal:" + ctx.id))
        self.widget = _row(QLabel(ctx.libelle()), None, self.spin)

    def load(self, card):
        self.spin.blockSignals(True)
        d = _defaut_pack(self.ctx)
        self.spin.setValue(float(next(x for x in (self.get(card, d), d, self.spin.minimum()) if x is not None)))
        self.spin.blockSignals(False)

    def apply(self, card):
        d = _defaut_pack(self.ctx)
        _put_ou_retirer(self, card, round(self.spin.value(), 1), round(float(d), 1) if d is not None else None)


class Choix(ChoixMasqueesMixin, FW):
    """Liste déroulante : options = params.options (valeur + libelle), ou spec.options. Valeur stockée = `valeur`."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.combo = QComboBox()
        self._tous = ctx.spec.get("options") or ctx.params.get("options") or []
        opts = [o for o in self._tous if not o.get("masque")]          # une entrée masquée d'une collection n'est plus proposée (la carte qui l'a déjà choisie la garde)
        for o in opts:
            self.combo.addItem(tr(str(o.get("libelle", o["valeur"]))), o["valeur"])
        self._defaut = next((d for d in (ctx.spec.get("defaut"), ctx.params.get("defaut"), ctx.params.get(ctx.spec.get("cle")), opts[0]["valeur"] if opts else None) if d is not None), None)       # défaut de l'entrée : spec, type (graphe, sinon nœud), sinon 1re option
        self.combo.currentIndexChanged.connect(lambda *_: ctx.edited(self, "choix:" + ctx.id))
        self._apercu = None
        self._pix: dict = {}
        if any(o.get("image") for o in opts):                     # liste d'images : une icône par choix et un aperçu à côté du champ
            for i, o in enumerate(opts):
                pm = self._pixmap(o.get("image"), 24)
                if pm is not None:
                    self.combo.setItemIcon(i, QIcon(pm))
                    self._pix[o["valeur"]] = o.get("image")
            self._apercu = QLabel()
            self._apercu.setFixedSize(56, 56)
            self._apercu.setAlignment(Qt.AlignCenter)
            self._apercu.setStyleSheet("border:1px solid #555;border-radius:4px;")
            self.combo.currentIndexChanged.connect(lambda *_: self._maj_apercu())
        self.widget = _row(*[QLabel(ctx.libelle()), None, self.combo] + [w for w in (self._apercu, bouton_gerer(self, self._tous)) if w is not None])          # + un bouton si la liste vient d'une collection

    def _pixmap(self, rel, cote):
        img = self.ctx.data.image(rel) if rel else None
        return QPixmap.fromImage(img).scaled(cote, cote, Qt.KeepAspectRatio, Qt.SmoothTransformation) if img is not None and not img.isNull() else None

    def _maj_apercu(self):
        if self._apercu is None:
            return
        pm = self._pixmap(self._pix.get(self.combo.currentData()), 52)
        if pm is None:
            self._apercu.clear()
        else:
            self._apercu.setPixmap(pm)

    def load(self, card):
        i = self._indice_valeur(self.get(card, self._defaut))
        self.combo.blockSignals(True)
        self.combo.setCurrentIndex(i)
        self.combo.blockSignals(False)
        self._maj_apercu()

    def apply(self, card):
        self.put(card, self.combo.currentData())


def _defaut_pack(ctx):
    """Valeur par défaut de l'entrée pour ce type (instance du graphe, sinon défaut du nœud, dont les jetons « $defauts.x » du pack)."""
    return champ_lie.valeur_propre(ctx.params.get(ctx.spec.get("cle")))


def _put_ou_retirer(fw, card, value, defaut):
    """Une entrée qui hérite du pack (`herite: true`) n'est enregistrée dans la carte que si elle diffère de la valeur du pack :
    sinon la clé est retirée, et la carte suit les changements du pack ou du style."""
    if fw.ctx.spec.get("herite") and defaut is not None and value == defaut:
        (card.get("valeurs") or {}).pop(fw.ctx.path(), None)
    else:
        fw.put(card, value)


class Case(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.widget = QCheckBox(ctx.libelle())
        self.widget.toggled.connect(lambda *_: ctx.edited(self))

    def load(self, card):
        d = _defaut_pack(self.ctx) if self.ctx.spec.get("herite") else False
        self.widget.setChecked(bool(self.get(card, d if d is not None else False)))

    def apply(self, card):
        _put_ou_retirer(self, card, self.widget.isChecked(), bool(_defaut_pack(self.ctx)) if _defaut_pack(self.ctx) is not None else None)


class Pourcentage(FW):
    """Rapport stocké (1,15) affiché en pourcentage de gain (15 %). Spec : min, max (en %), herite."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.spin = SpinSur(int(ctx.spec.get("min", 0)), int(ctx.spec.get("max", 100)))
        self.spin.setSuffix(" %")
        self.spin.setKeyboardTracking(False)
        self.spin.valueChanged.connect(lambda *_: ctx.edited(self, "pct:" + ctx.id))
        self.widget = _row(QLabel(ctx.libelle()), None, self.spin)

    def _pct(self, ratio):
        return int(round((float(ratio) - 1.0) * 100))

    def load(self, card):
        d = _defaut_pack(self.ctx)
        self.spin.blockSignals(True)
        self.spin.setValue(self._pct(self.get(card, d if d is not None else 1.0)))
        self.spin.blockSignals(False)

    def apply(self, card):
        d = _defaut_pack(self.ctx)
        ratio = round(1.0 + self.spin.value() / 100.0, 4)
        if d is not None and self._pct(d) == self.spin.value():          # valeur inchangée du pack : on garde la valeur exacte (1,15)
            ratio = float(d)
        _put_ou_retirer(self, card, ratio, float(d) if d is not None else None)


class FormatTexte(FW):
    """Barre de boutons G / I / S (même aspect que sous Ambiance et Règles) pour les cases gras / italique / souligné d'un texte.
    Une seule barre par instance : elle regroupe toutes les entrées `widget: "format"` que le pack expose pour cette instance."""

    GLYPHS = {"gras": ("G", "font-weight:bold;"), "italique": ("I", "font-style:italic;"), "souligne": ("S", "text-decoration:underline;")}

    def __init__(self, ctx, keys):
        super().__init__(ctx)
        self.keys = keys
        self.btns = {}
        self.widget = QWidget()
        bar = QHBoxLayout(self.widget)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(4)
        for k in keys:
            if k == "sans_accents":          # case, pas bouton : le texte saisi garde ses accents, seul le dessin les retire
                b = QCheckBox(tr("Sans accents"))
                b.setToolTip(tr("Dessine le texte sans accents (É devient E) ; la saisie garde ses accents."))
                b.toggled.connect(lambda *_: ctx.edited(self))
                bar.addWidget(b)
                self.btns[k] = b
                continue
            glyph, css = self.GLYPHS.get(k, (k[:1].upper(), ""))
            b = QToolButton(text=tr(glyph))
            b.setCheckable(True)
            b.setFixedSize(30, 26)
            b.setObjectName("fmtButton")
            b.setStyleSheet(css)
            b.setToolTip(tr({"gras": "Gras", "italique": "Italique", "souligne": "Souligné"}.get(k, k)))
            b.toggled.connect(lambda *_: ctx.edited(self))
            bar.addWidget(b)
            self.btns[k] = b
        bar.addStretch(1)
        indice = next((c.get("indice") for c in ctx.inst["champs"] if c.get("widget") == "format" and c.get("indice")), None)
        if indice:                       # texte d'aide (à droite) : fourni par le pack
            hint = QLabel(tr(indice))
            hint.setObjectName("muted")
            bar.addWidget(hint)

    def _addr(self, k):
        return f"{self.ctx.id}.{k}"

    def load(self, card):
        for k, b in self.btns.items():
            b.blockSignals(True)
            b.setChecked(bool(self.ctx.data.val(card, self._addr(k), False)))
            b.blockSignals(False)

    def apply(self, card):
        for k, b in self.btns.items():
            self.ctx.data.setval(card, self._addr(k), b.isChecked())


class InterligneAuto(FW):
    """Case « Interligne : auto » (le pas des lignes se calcule sur l'encre, avec l'espace du pack) + champ manuel en % de la taille.
    Cochée : on garde ce que donne le pack (la clé est retirée de la carte). Décochée : la valeur manuelle est enregistrée dans `<instance>.interligne`."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.chk = QCheckBox(tr("{label} — auto", label=ctx.libelle()))
        self.chk.setChecked(True)
        self.spin = _spin(30, 200, " %")
        self.spin.setEnabled(False)
        self.chk.toggled.connect(self._toggled)
        self.spin.valueChanged.connect(lambda *_: None if self.chk.isChecked() else ctx.edited(self, "interligne:" + ctx.id))
        self.widget = _row(self.chk, None, self.spin)

    def _toggled(self, auto):
        self.spin.setEnabled(not auto)
        self.ctx.edited(self, None)

    def _defaut_auto(self) -> bool:
        d = _defaut_pack(self.ctx)
        return True if d is None else bool(d)

    def load(self, card):
        auto = bool(self.get(card, self._defaut_auto()))
        ratio = self.ctx.data.val(card, f"{self.ctx.id}.interligne", self.ctx.params.get("interligne", 0.8))
        self.chk.blockSignals(True)
        self.chk.setChecked(auto)
        self.chk.blockSignals(False)
        self.spin.blockSignals(True)
        self.spin.setValue(int(round(float(ratio or 0.8) * 100)))
        self.spin.blockSignals(False)
        self.spin.setEnabled(not auto)

    def apply(self, card):
        auto = self.chk.isChecked()
        if auto == self._defaut_auto():
            (card.get("valeurs") or {}).pop(self.ctx.path(), None)
        else:
            self.put(card, auto)
        if not auto:
            self.ctx.data.setval(card, f"{self.ctx.id}.interligne", round(self.spin.value() / 100.0, 4))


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
        self.chk.setChecked(bool(self.ctx.data.val(card, self._actif, self._actif_def)) if self._actif else True)
        self.edit.setText(str(self.get(card, "")))
        self._enable()

    def apply(self, card):
        if self._actif:
            self.ctx.data.setval(card, self._actif, self.chk.isChecked())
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


class Contour(FW):
    """Contour optionnel d'un texte : case + peinture (dégradé du texte, dégradé, couleur) + épaisseur en pixels.
    Valeur : None (pas de contour) ou {"ep": px, "peinture": {"type": "texte"} | couleur | dégradé}."""
    DEFAUT = {"ep": 10, "peinture": {"type": "couleur", "couleur": "#000000"}}

    def __init__(self, ctx):
        super().__init__(ctx)
        self._v = None
        self.chk = QCheckBox(ctx.libelle())
        self.btn = PeintureButton(ctx.data, with_text=True)
        self.spin = _spin(1, 200, tr(" px"))
        self.chk.toggled.connect(self._toggled)
        self.btn.changed.connect(lambda p: self._set(peinture=p))
        self.spin.valueChanged.connect(lambda v: self._set(ep=v))
        self.widget = _row(self.chk, None, self.btn, self.spin)

    def _toggled(self, on):
        self._v = copy.deepcopy(self.DEFAUT) if on else None
        self._show()
        self.ctx.edited(self, "contour:" + self.ctx.id)

    def _set(self, **kw):
        if self._v is not None:
            self._v.update(kw)
            self.ctx.edited(self, "contour:" + self.ctx.id)

    def _show(self):
        on = self._v is not None
        for w, val in ((self.chk, on),):
            w.blockSignals(True)
            w.setChecked(val)
            w.blockSignals(False)
        self.btn.setEnabled(on)
        self.spin.setEnabled(on)
        self.btn.set_value((self._v or self.DEFAUT)["peinture"])
        self.spin.blockSignals(True)
        self.spin.setValue(int((self._v or self.DEFAUT)["ep"]))
        self.spin.blockSignals(False)

    def load(self, card):
        v = self.get(card)
        self._v = {**self.DEFAUT, **copy.deepcopy(v)} if isinstance(v, dict) and v else None       # clés manquantes : celles par défaut
        self._show()

    def apply(self, card):
        self.put(card, copy.deepcopy(self._v))


class Police(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self._v = ctx.defaut_police
        self.combo = FontCombo(ctx.data)
        self.combo.changed.connect(self._changed)
        self.widget = _row(ctx.libelle(), None, self.combo)

    def _changed(self, fam):
        self._v = fam
        self.ctx.edited(self, "font:" + self.ctx.id)

    def load(self, card):
        self._v = self.get(card, self.ctx.defaut_police)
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
        key = self.ctx.spec.get("size_key") or self.ctx.id
        if self.chk.isChecked() and key in sizes:
            self.spin.blockSignals(True)
            self.spin.setValue(int(sizes[key]))
            self.spin.blockSignals(False)


class CaseActif(FW):
    """Case qui active ou retire un élément optionnel (valeur booléenne `<instance>.actif`) — ex. les bandeaux noirs."""

    def __init__(self, ctx):
        super().__init__(ctx)
        self.widget = QCheckBox(ctx.libelle())
        self.widget.toggled.connect(lambda *_: ctx.edited(self))

    def load(self, card):
        defaut = bool((self.ctx.data.element_specs(self.ctx.type_id).get(self.element) or {}).get("actif_defaut", False))     # valeur absente : celle que le rendu applique
        self.widget.setChecked(bool(self.get(card, defaut)))

    def apply(self, card):
        self.put(card, self.widget.isChecked())

    def set_states(self, el):
        st = el.get(self.element, "oui")
        self.visible = st == "option"
        self.widget.setVisible(self.visible)


BUILTIN = {"ligne": Ligne, "multiligne": Multiligne, "riche": Riche, "nombre": Nombre, "pourcentage": Pourcentage, "choix": Choix, "case": Case,
           "ligne_option": LigneOption, "image_perso": lambda ctx: importlib.import_module(".image_perso", __package__).ImagePerso(ctx), "pastille": LigneOption, "peinture": Peinture, "contour": Contour, "opacite": lambda ctx: importlib.import_module(".champ_forme", __package__).Opacite(ctx), "bordure": lambda ctx: importlib.import_module(".champ_forme", __package__).Bordure(ctx), "teinte": lambda ctx: importlib.import_module(".champ_forme", __package__).Teinte(ctx), "police": Police,
           "decimal": Decimal, "taille_auto": TailleAuto, "interligne_auto": InterligneAuto, "case_actif": CaseActif, "case_image": CaseActif, "info": Info}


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

    def _make(self, inst, spec, kind):
        ctx = UiCtx(self, inst, spec)
        w = spec.get("widget", "ligne")
        if w == "perso":
            try:
                ui = inst["node"].ui_module()
            except PermissionError:                  # code du pack non autorisé : pas de widget perso
                return None
            fn = getattr(ui, "creer", None) if ui else None
            if fn is None:
                return None
            return fn(spec.get("perso", spec["cle"]), ctx)
        if w == "format":
            if kind != "champ":
                return None
            keys = [c["cle"] for c in inst["champs"] if c.get("widget") == "format"]
            if spec["cle"] != keys[0]:          # une seule barre pour toute l'instance
                return None
            return FormatTexte(ctx, keys)
        cls = BUILTIN.get(w)
        return cls(ctx) if cls else None

    def mark_ecarts(self, card: dict) -> None:
        """Pastille ◆ sur les champs dont la valeur est propre à cette carte (réglage « cette carte uniquement » d'une série)."""
        own = {k[8:] for k in ((card.get("serie") or {}).get("ecarts") or []) if k.startswith("valeurs:")}
        for fw in self.fws:
            try:
                path = fw.ctx.path()
            except Exception:
                continue
            on = path in own
            if fw.own_label is not None:                  # champ à libellé séparé (texte) : la pastille suit le libellé
                base = getattr(fw, "_lab_base", None)
                if base is None:
                    base = fw._lab_base = fw.own_label.text()
                fw.own_label.setText(base + ("  ◆" if on else ""))
                fw.own_label.setToolTip(tr("Réglage propre à cette carte (la série ne l'écrase pas)") if on else "")
                continue
            dot = getattr(fw, "_dot", None)
            if dot is None:
                lay = fw.widget.layout() if fw.widget is not None else None
                if lay is None or not on:
                    continue
                dot = QLabel("◆")
                dot.setObjectName("warn")                                   # orange du thème (QLabel#warn)
                dot.setToolTip(tr("Réglage propre à cette carte (la série ne l'écrase pas)"))
                lay.insertWidget(0, dot)
                fw._dot = dot
            dot.setVisible(on)

    def rebuild(self, type_id: str):
        self._clear()
        self.type_id = type_id
        data = self.win.data
        order = data.instances(type_id)
        # --- contenu
        secs: dict[str, tuple[Section, list[FW]]] = {}
        if getattr(self.win, "editeur", None):                 # éditeur de type : la liste des éléments, chacun avec son engrenage de réglages
            sec = Section(tr("Éléments du type"))
            self.content_layout.addWidget(sec)
            self._built.append(sec)
            variante = self.win.editeur.get("variante")
            for iid, libelle in data.blocs_du_type(type_id):
                sec.add(ligne_element(self.win, iid, libelle, texte_resume(data.resume_element(type_id, iid, variante))))
        for inst in order:
            made = []
            for spec in inst["champs"]:
                fw = self._make(inst, spec, "champ")
                if fw is not None:
                    fw.kind = "champ"
                    made.append(fw)
            # la barre G / I / S se place sous le libellé du champ texte, au-dessus de la saisie (comme sous « Règles »)
            bars = [f for f in made if isinstance(f, FormatTexte)]
            rest = [f for f in made if not isinstance(f, FormatTexte)]
            host = next((f for f in rest if f.own_label is not None), None)
            for fw in rest:
                title = inst["section"] if inst["has_section"] else inst["nom"]
                extra = bars if fw is host else []
                if title == "":
                    for f in extra:
                        self.content_layout.addWidget(f.widget)
                        self._built.append(f.widget)
                        self.sections.append((f.widget, [f]))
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
                    for f in extra:
                        sec.add(f.widget)
                        lst.append(f)
                    sec.add(fw.widget)
                    lst.append(fw)
                self.fws.extend([fw] + extra)
            if bars and host is None:          # pas de champ texte dans l'instance : la barre seule
                for f in bars:
                    title = inst["section"] if inst["has_section"] else inst["nom"]
                    if title not in secs:
                        sec = Section(tr(title))
                        self.content_layout.addWidget(sec)
                        self._built.append(sec)
                        secs[title] = (sec, [])
                        self.sections.append((sec, secs[title][1]))
                    secs[title][0].add(f.widget)
                    secs[title][1].append(f)
                    self.fws.append(f)
        # --- style
        pending = []
        for inst in order:
            for st in inst["styles"]:
                fw = self._make(inst, st, "style")
                if fw is None:
                    continue
                fw.kind = "style"
                title = importlib.import_module(".titres_style", __package__).titre_section(self.win, inst, st, STYLE_SECTIONS)
                pending.append((title, importlib.import_module(".valeur_origine", __package__).avec_bouton(self.win, fw)))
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
        marge = MargeCarte(self)                                     # section commune à tous les types : marge du dessin dans la carte
        sec = Section(tr("Marge"))
        self.style_layout.addWidget(sec)
        self._built.append(sec)
        sec.add(marge.widget)
        self.sections.append((sec, [marge]))
        self.fws.append(marge)

    # -- état <-> cartes
    def load(self, card: dict):
        el = self.win.data.elements(card)
        for fw in self.fws:
            champ_lie.charger(fw, card)
        self.apply_states(el)
        for fw in self.fws:
            fw.maj_dependances(card)
        self._sections_visibles()

    def apply_states(self, el: dict):
        for fw in self.fws:
            fw.set_states(el)
        self._sections_visibles()

    def _sections_visibles(self):
        for sec, lst in self.sections:
            sec.setVisible(any(f.visible for f in lst))

    def edited(self, fw: FW, commit_key: str | None):
        win = self.win
        if win._loading:
            return
        fw.apply(win.card)
        for f in self.fws:
            f.maj_dependances(win.card)
        self._sections_visibles()
        win.commit(commit_key)
        win.refresh_layers()
        win._update_style_label()

    def show_sizes(self, sizes: dict):
        for fw in self.fws:
            fw.show_sizes(sizes)
