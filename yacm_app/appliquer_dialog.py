"""Fenêtre « Appliquer à d'autres cartes » : quels réglages (champs identiques) et quelles cartes."""
from __future__ import annotations
import logging

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QRadioButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from yacm_engine import appliquer as A
from yacm_engine.i18n import tr

_log = logging.getLogger(__name__)


class ApplyToCardsDialog(QDialog):
    def __init__(self, win, scope: str = "deck"):
        super().__init__(win)
        self.win, self.data = win, win.data
        self.source, self.source_path = win.card, Path(win.path)
        self.setWindowTitle(tr("Appliquer à d'autres cartes"))
        self.setMinimumSize(980, 640)
        d = self.data
        baseline = win.etat_de_reference() or d._state_of(self.source_path)       # depuis l'ouverture, pas depuis le dernier enregistrement
        self.cands = d.apply_candidates(self.source, baseline)
        self.files = [f for f in d.card_files() if f.resolve() != self.source_path.resolve()]
        self.cache = {}
        for f in self.files:
            try:
                self.cache[f] = d.load_card(f)
            except Exception:                                  # une carte illisible n'empêche pas d'ouvrir la fenêtre
                _log.warning("carte illisible : %s", f, exc_info=True)
        sid = (self.source.get("serie") or {}).get("id")
        self.members = {f for f, _ in d.serie_members(sid)} if sid and d.serie_infos(sid) else set()
        self.members = {f for f in self.files if f.resolve() in {m.resolve() for m in self.members}}

        root = QHBoxLayout(self)
        # ------------------------------------------------------------ colonne gauche : réglages
        left = QVBoxLayout()
        left.addWidget(QLabel(tr("<b>1 · Réglages à appliquer</b>")))
        info = QLabel(tr("Un réglage s'applique aux cartes qui ont le <b>même champ</b> (même nom sur le même type d'élément), même si "
                         "leur type est différent. ● = modifié depuis l'ouverture de la carte."))
        info.setWordWrap(True)
        info.setObjectName("muted")
        left.addWidget(info)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(2)
        self.tree.setHeaderLabels([tr("Réglage"), tr("Cartes")])
        self.tree.setColumnWidth(0, 330)
        self.tree.setRootIsDecorated(True)
        left.addWidget(self.tree, 1)
        self.chk_all = QCheckBox(tr("Afficher tous les réglages"))
        self.chk_all.setToolTip(tr("Ajoute les réglages que vous n'avez pas modifiés : champs communs et éléments des cartes"))
        left.addWidget(self.chk_all)
        row = QHBoxLayout()
        for txt, fn in ((tr("Tout cocher"), lambda: self._check_all(True)), (tr("Tout décocher"), lambda: self._check_all(False))):
            b = QPushButton(txt)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        left.addLayout(row)
        root.addLayout(left, 5)
        # ------------------------------------------------------------ colonne droite : cartes
        right = QVBoxLayout()
        right.addWidget(QLabel(tr("<b>2 · Cartes concernées</b>")))
        self.r_serie = QRadioButton(tr("La série entière"))
        self.r_deck = QRadioButton(tr("Le deck entier"))
        self.r_sel = QRadioButton(tr("Une sélection de cartes"))
        for r in (self.r_serie, self.r_deck, self.r_sel):
            right.addWidget(r)
        self.r_serie.setVisible(bool(self.members))
        self.lst = QListWidget()
        self.lst.setSelectionMode(QAbstractItemView.NoSelection)
        for f in self.files:
            c = self.cache.get(f)
            it = QListWidgetItem(f"{d.card_title(c) or f.stem}   ·   {f.name}" if c else f.name)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked)
            it.setData(Qt.UserRole, str(f))
            self.lst.addItem(it)
        right.addWidget(self.lst, 1)
        srow = QHBoxLayout()
        self.short = []
        for txt, fn in ((tr("Tout"), lambda: self._pick(lambda c, f: True)), (tr("Aucune"), lambda: self._pick(lambda c, f: False)),
                        (tr("Même type"), lambda: self._pick(lambda c, f: c.get("type") == self.source.get("type"))),
                        (tr("Même style"), lambda: self._pick(lambda c, f: (c.get("style_origine") or {}).get("id") == (self.source.get("style_origine") or {}).get("id")))):
            b = QPushButton(txt)
            b.clicked.connect(fn)
            srow.addWidget(b)
            self.short.append(b)
        right.addLayout(srow)
        self.chk_ecarts = QCheckBox(tr("Écraser aussi les réglages propres des cartes de série"))
        self.chk_ecarts.setToolTip(tr("Par défaut, un réglage propre à une carte de série (◆) est protégé"))
        right.addWidget(self.chk_ecarts)
        self.chk_replace = QCheckBox(tr("Remplacer les objets existants"))
        self.warn = QLabel(tr("⚠  Les objets ajoutés à la main sur les cartes choisies seront supprimés, puis remplacés par ceux que vous avez cochés."))
        self.warn.setWordWrap(True)
        self.warn.setStyleSheet("color:#e0603c;")
        self.warn.setVisible(False)
        right.addWidget(self.chk_replace)
        right.addWidget(self.warn)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        right.addWidget(self.lbl)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText(tr("Appliquer"))
        self.bb.accepted.connect(self._accept)
        self.bb.rejected.connect(self.reject)
        right.addWidget(self.bb)
        root.addLayout(right, 4)

        self._fill()
        {"serie": self.r_serie, "deck": self.r_deck, "sel": self.r_sel}.get(scope, self.r_deck).setChecked(True)
        if scope == "serie" and not self.members:
            self.r_deck.setChecked(True)
        self.tree.itemChanged.connect(lambda *_: self._update())
        self.chk_all.toggled.connect(lambda *_: self._fill())
        for r in (self.r_serie, self.r_deck, self.r_sel):
            r.toggled.connect(lambda *_: self._update())
        self.lst.itemChanged.connect(lambda *_: self._update())
        self.chk_ecarts.toggled.connect(lambda *_: self._update())
        self.chk_replace.toggled.connect(lambda on: (self.warn.setVisible(on), self._update()))
        self._update()

    # ------------------------------------------------------------------
    def _label(self, c: dict) -> str:
        d, k = self.data, c["key"]
        kind, _, name = k.partition(":")
        if kind == "valeurs":
            return d.path_label(self.source.get("type"), name)
        if kind == "etats":
            iid, _, sub = name.partition(".")
            return d.path_label(self.source.get("type"), f"{iid}.actif") + (f" › {sub}" if sub else "")
        if k == "ordre":
            return tr("Ordre des calques")
        if k == "verrous":
            return tr("Verrous des calques")
        o = next((x for x in self.source.get("objets") or [] if x["id"] == name), {})
        return ("🖼 " if o.get("kind") == "image" else "🅣 ") + str(o.get("nom") or name)

    def _checked_keys(self) -> set[str]:
        keys = set()
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            for j in range(g.childCount()):
                it = g.child(j)
                if it.checkState(0) == Qt.Checked:
                    keys.add(it.data(0, Qt.UserRole))
        return keys

    def _fill(self):
        keep = self._checked_keys() if self.tree.topLevelItemCount() else None
        self.tree.blockSignals(True)
        self.tree.clear()
        show_all = self.chk_all.isChecked()
        bold = QFont(self.font()); bold.setBold(True)
        for gid, glabel in A.GROUPES:
            items = [c for c in self.cands if c["groupe"] == gid and (c["modifie"] or show_all)]
            if not items:
                continue
            g = QTreeWidgetItem([tr(glabel), ""])
            g.setFlags(Qt.ItemIsEnabled)
            g.setFont(0, bold)
            self.tree.addTopLevelItem(g)
            for c in items:
                it = QTreeWidgetItem([("● " if c["modifie"] else "") + self._label(c), ""])
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                it.setData(0, Qt.UserRole, c["key"])
                on = (c["key"] in keep) if keep is not None else (c["modifie"] and gid == "apparence")
                it.setCheckState(0, Qt.Checked if on else Qt.Unchecked)
                if c["modifie"]:
                    it.setFont(0, bold)
                g.addChild(it)
            g.setExpanded(True)
        self.tree.blockSignals(False)
        self._update()

    def _check_all(self, on: bool):
        self.tree.blockSignals(True)
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            for j in range(g.childCount()):
                g.child(j).setCheckState(0, Qt.Checked if on else Qt.Unchecked)
        self.tree.blockSignals(False)
        self._update()

    def _pick(self, pred):
        self.r_sel.setChecked(True)
        self.lst.blockSignals(True)
        for i in range(self.lst.count()):
            it = self.lst.item(i)
            f = Path(it.data(Qt.UserRole))
            c = self.cache.get(f) or {}
            it.setCheckState(Qt.Checked if pred(c, f) else Qt.Unchecked)
        self.lst.blockSignals(False)
        self._update()

    def targets(self) -> list[Path]:
        if self.r_serie.isChecked():
            return [f for f in self.files if f in self.members]
        if self.r_deck.isChecked():
            return list(self.files)
        return [Path(self.lst.item(i).data(Qt.UserRole)) for i in range(self.lst.count()) if self.lst.item(i).checkState() == Qt.Checked]

    def options(self) -> dict:
        return {"overwrite_ecarts": self.chk_ecarts.isChecked(), "replace_objects": self.chk_replace.isChecked(),
                "as_series": self.r_serie.isChecked()}

    def keys(self) -> list[str]:
        order = [c["key"] for c in self.cands]
        ck = self._checked_keys()
        return [k for k in order if k in ck]

    def _update(self):
        self.lst.setEnabled(self.r_sel.isChecked())
        for b in self.short:
            b.setEnabled(self.r_sel.isEnabled())
        tg = self.targets()
        # colonne « Cartes » : sur combien de cartes visées le champ existe
        self.tree.blockSignals(True)
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            for j in range(g.childCount()):
                it = g.child(j)
                k = it.data(0, Qt.UserRole)
                n = sum(1 for f in tg if f in self.cache and A.applicable(self.data.pack, self.source, self.cache[f], k))
                it.setText(1, f"{n} / {len(tg)}")
        self.tree.blockSignals(False)
        keys = self.keys()
        o = self.options()
        plan = self.data.apply_plan(self.source, keys, tg, o["overwrite_ecarts"], o["as_series"], o["replace_objects"], self.cache) if keys and tg else {}
        n_mod = sum(1 for p in plan.values() if p["cles"])
        n_prot = sum(1 for p in plan.values() if p["protegees"])
        txt = tr("<b>{n} carte(s) seront modifiées</b> sur {m} visée(s).", n=n_mod, m=len(tg))
        if n_prot:
            txt += "  " + tr("{n} protégée(s) par un réglage propre (◆).", n=n_prot)
        if keys and tg and not n_mod and not n_prot:
            txt += "  " + tr("Les cartes visées ont déjà ces réglages, ou n'ont pas ces champs.")
        self.lbl.setText(txt)
        self.bb.button(QDialogButtonBox.Ok).setEnabled(bool(keys) and n_mod > 0)

    def _accept(self):
        if self.chk_replace.isChecked() and any(k.startswith("objet:") for k in self.keys()):
            from PySide6.QtWidgets import QMessageBox
            n = sum(len(self.cache[f].get("objets") or []) for f in self.targets() if f in self.cache)
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle(tr("Remplacer les objets existants"))
            box.setText(tr("{n} objet(s) ajouté(s) à la main sur {m} carte(s) vont être supprimés, puis remplacés.", n=n, m=len(self.targets())))
            b = box.addButton(tr("Remplacer"), QMessageBox.DestructiveRole)
            box.addButton(tr("Annuler"), QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is not b:
                return
        self.accept()
