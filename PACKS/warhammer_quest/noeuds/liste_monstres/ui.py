"""Éditeur des monstres de la fiche : 1 ou 2 monstres (nom, stats, pièce d'or, jets pour toucher auto ou manuels)."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget)

from yacm_app.interface import FW
from yacm_app.widgets import Section
from yacm_engine.i18n import tr


class MonsterEditor(QWidget):
    changed = Signal()

    def __init__(self, stats, jets, parent=None):
        super().__init__(parent)
        self.stats, self.jets = stats, jets          # [(clé, libellé)] et jets(combat) -> 10 valeurs
        self._loading = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)

        self.f_nom = QLineEdit()
        self.f_nom.setPlaceholderText(tr("affiché en mode 2 monstres"))
        self.f_nom.textChanged.connect(self._edited)
        lab = QLabel(tr("Nom"))
        lab.setObjectName("fieldLabel")
        lay.addWidget(lab)
        lay.addWidget(self.f_nom)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        self.f_stat: dict[str, QLineEdit] = {}
        for r, (key, label) in enumerate(self.stats):
            grid.addWidget(QLabel(tr(label)), r, 0)
            e = QLineEdit()
            e.setMaximumWidth(150)
            e.textChanged.connect(self._stat_edited)
            grid.addWidget(e, r, 1)
            self.f_stat[key] = e
        grid.setColumnStretch(2, 1)
        self.w_stats = QWidget()
        grid.setContentsMargins(0, 0, 0, 0)
        self.w_stats.setLayout(grid)
        lay.addWidget(self.w_stats)

        row = QHBoxLayout()
        self.chk_or = QCheckBox(tr("Pièce d'or — valeur :"))
        self.chk_or.toggled.connect(self._or_toggled)
        self.f_or = QLineEdit()
        self.f_or.setMaximumWidth(110)
        self.f_or.textChanged.connect(self._edited)
        row.addWidget(self.chk_or)
        row.addStretch(1)
        row.addWidget(self.f_or)
        row.setContentsMargins(0, 0, 0, 0)
        self.w_gold = QWidget()
        self.w_gold.setLayout(row)
        lay.addWidget(self.w_gold)

        self.chk_auto = QCheckBox(tr("Jets pour toucher automatiques (selon le Combat)"))
        self.chk_auto.toggled.connect(self._auto_toggled)
        self.w_hits = QWidget()
        hl = QVBoxLayout(self.w_hits)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(6)
        hl.addWidget(self.chk_auto)
        tg = QGridLayout()
        tg.setHorizontalSpacing(4)
        tg.setVerticalSpacing(2)
        self.f_hit: list[QLineEdit] = []
        for c in range(10):
            tg.addWidget(QLabel(str(c + 1)), 0 if c < 5 else 2, c % 5, Qt.AlignHCenter)
            e = QLineEdit()
            e.setMaximumWidth(48)
            e.setAlignment(Qt.AlignCenter)
            e.textChanged.connect(self._edited)
            tg.addWidget(e, 1 if c < 5 else 3, c % 5)
            self.f_hit.append(e)
        tg.setColumnStretch(5, 1)
        hl.addLayout(tg)
        hint = QLabel(tr("Colonnes : Combat de l'adversaire, de 1 à 10."))
        hint.setObjectName("muted")
        hl.addWidget(hint)
        lay.addWidget(self.w_hits)

    def set_parts(self, stats: bool, gold: str):
        """Éléments du modèle : tableau de stats / jets pour toucher, pièce d'or (« oui » : case masquée et cochée)."""
        self.w_stats.setVisible(stats)
        self.w_hits.setVisible(stats)
        self.w_gold.setVisible(gold != "non")
        self.chk_or.setVisible(gold == "option")
        self._gold = gold

    # ------------------------------------------------------------------ modèle <-> widgets
    def new_monster(self) -> dict:
        return {"nom": "", "stats": {k: "" for k, _ in self.stats}, "or": "", "toucher_auto": True, "toucher": [""] * 10}

    def set_monster(self, m: dict | None):
        m = m or self.new_monster()
        self._loading = True
        self.f_nom.setText(m.get("nom", ""))
        for key, e in self.f_stat.items():
            e.setText(str((m.get("stats") or {}).get(key, "")))
        self._or_saved = str(m.get("or", ""))
        self.chk_or.setChecked(bool(str(m.get("or", "")).strip()) or getattr(self, "_gold", "option") == "oui")
        self.f_or.setText(str(m.get("or", "")))
        self.f_or.setEnabled(self.chk_or.isChecked())
        self.chk_auto.setChecked(bool(m.get("toucher_auto", True)))
        manual = [str(x) for x in (m.get("toucher") or [])][:10]
        manual += [""] * (10 - len(manual))
        for e, v in zip(self.f_hit, manual):
            e.setText(v)
        self._loading = False
        self._refresh_hits()

    def get(self) -> dict:
        auto = self.chk_auto.isChecked()
        return {"nom": self.f_nom.text(),
                "stats": {k: e.text() for k, e in self.f_stat.items()},
                "or": (getattr(self, "_or_saved", "") if getattr(self, "_gold", "option") == "non"
                       else self.f_or.text() if self.chk_or.isChecked() else ""),
                "toucher_auto": auto,
                "toucher": [e.text() for e in self.f_hit]}

    # ------------------------------------------------------------------ interactions
    def _refresh_hits(self):
        """Auto : les cases montrent (et verrouillent) les jets calculés ; manuel : elles sont libres."""
        auto = self.chk_auto.isChecked()
        self._loading = True
        if auto:
            for e, v in zip(self.f_hit, self.jets(self.f_stat["combat"].text())):
                e.setText(v)
        for e in self.f_hit:
            e.setEnabled(not auto)
        self._loading = False

    def _stat_edited(self, *_):
        if self._loading:
            return
        if self.chk_auto.isChecked():
            self._refresh_hits()
        self.changed.emit()

    def _or_toggled(self, on):
        self.f_or.setEnabled(on)
        if on and not self.f_or.text().strip() and not self._loading:
            self.f_or.setText("0")
        self._edited()

    def _auto_toggled(self, on):
        if self._loading:
            return
        if on:
            self._refresh_hits()
        else:                                   # on repart des valeurs calculées pour les corriger
            for e in self.f_hit:
                e.setEnabled(True)
        self.changed.emit()

    def _edited(self, *_):
        if not self._loading:
            self.changed.emit()


class Monstres(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.maxi = int(ctx.params.get("max", 2))
        self.stats = [tuple(s) for s in ctx.params.get("stats") or []]
        lib = ctx.node._load_py("lib.py")
        rendu = ctx.node._load_py("rendu.py")
        self._new = lambda: rendu.nouveau_monstre(self.stats)
        pack = ctx.data.pack
        parts = {inst["noeud"]: inst["id"] for inst in ctx.data.instances(ctx.type_id)}
        self.id_stats, self.id_or = parts.get("tableau_monstres"), parts.get("pieces_monstres")
        table_name = ctx.data.params_of(ctx.type_id, self.id_stats).get("table_jets", "jets_pour_toucher") if self.id_stats else ""
        jets = lambda combat: lib.jets(pack.table(table_name), combat)       # noqa: E731
        self.widget = QWidget()
        v = QVBoxLayout(self.widget)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        self.eds, self.secs = [], []
        for i in range(self.maxi):
            sec = Section(tr("Monstre {n}", n=i + 1))
            ed = MonsterEditor(self.stats, jets)
            ed.changed.connect(lambda: ctx.edited(self, "mon"))
            sec.add(ed)
            v.addWidget(sec)
            self.eds.append(ed)
            self.secs.append(sec)
        self.btn_add = QPushButton(tr("＋ Ajouter un second monstre"))
        self.btn_add.clicked.connect(self._add)
        self.btn_del = QPushButton(tr("Retirer le second monstre"))
        self.btn_del.clicked.connect(self._del)
        v.addWidget(self.btn_add)
        v.addWidget(self.btn_del)

    def _mons(self, card) -> list:
        return [m for m in (self.get(card) or []) if isinstance(m, dict)] or [self._new()]      # une entrée qui n'est pas un monstre est ignorée

    def load(self, card):
        mons = self._mons(card)
        self.put(card, mons)
        for i, (ed, sec) in enumerate(zip(self.eds, self.secs)):
            ed.set_monster(mons[i] if i < len(mons) else None)
            sec.setVisible(i < len(mons))
        self.btn_add.setVisible(len(mons) < self.maxi)
        self.btn_del.setVisible(len(mons) > 1)

    def apply(self, card):
        n = len(self._mons(card))
        self.put(card, [self.eds[i].get() for i in range(n)])

    def _add(self):
        win = self.ctx.win
        mons = self._mons(win.card)
        if len(mons) < self.maxi:
            self.put(win.card, mons + [self._new()])
            win.commit()
            win.sync_ui()

    def _del(self):
        win = self.ctx.win
        mons = self._mons(win.card)
        if len(mons) > 1:
            self.put(win.card, mons[:-1])
            win.commit()
            win.sync_ui()

    def set_states(self, el):
        self.visible = True
        for ed in self.eds:
            ed.set_parts(el.get(self.id_stats, "non") != "non" if self.id_stats else False, el.get(self.id_or, "non") if self.id_or else "non")


def creer(nom, ctx):
    return Monstres(ctx)
