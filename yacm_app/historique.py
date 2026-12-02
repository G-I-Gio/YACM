"""Onglet « Historique » : versions de la carte ouverte et opérations du deck (mémoire de la session, rien n'est jamais effacé)."""
from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QSpinBox,
                               QTabWidget, QVBoxLayout, QWidget)

from yacm_engine.i18n import tr
from .widgets import Section
from .erreurs import afficher_erreur


def _hm(t: float) -> str:
    return time.strftime("%H:%M:%S", time.localtime(t))


class HistoryPanel(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)
        s = Section(tr("Historique de la session"))
        info = QLabel(tr("Chaque enregistrement et chaque opération sur plusieurs cartes est mémorisé. Revenir en arrière n'efface "
                         "rien : la restauration est elle-même ajoutée à l'historique. Il est vidé à la fermeture du deck."))
        info.setWordWrap(True)
        info.setObjectName("muted")
        s.add(info)
        self.tabs = QTabWidget()
        # --- cette carte
        page = QWidget()
        pl = QVBoxLayout(page)
        self.lst_card = QListWidget()
        self.lst_card.setMinimumHeight(190)
        self.lst_card.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.lst_card.itemSelectionChanged.connect(self._enable)
        pl.addWidget(self.lst_card)
        self.b_restore = QPushButton(tr("Revenir à cet état"))
        self.b_restore.clicked.connect(self.restore_card)
        pl.addWidget(self.b_restore)
        row = QHBoxLayout()
        self.b_lock = QPushButton(tr("Verrouiller"))
        self.b_lock.setToolTip(tr("Une version verrouillée est protégée : la limite ne l'efface pas et elle ne peut pas être supprimée"))
        self.b_lock.clicked.connect(lambda: self.toggle_lock(False))
        self.b_unlock = QPushButton(tr("Déverrouiller"))
        self.b_unlock.clicked.connect(lambda: self.toggle_lock(True))
        self.b_del = QPushButton(tr("Supprimer"))
        self.b_del.setToolTip(tr("Retire définitivement ces versions de l'historique (la plus récente et les verrouillées sont protégées)"))
        self.b_del.clicked.connect(self.delete_versions)
        for b in (self.b_lock, self.b_unlock, self.b_del):
            row.addWidget(b)
        w_ = QWidget(); w_.setLayout(row); row.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(w_)
        self.lbl_card = QLabel("")
        self.lbl_card.setObjectName("muted")
        self.lbl_card.setWordWrap(True)
        pl.addWidget(self.lbl_card)
        self.tabs.addTab(page, tr("Cette carte"))
        # --- deck
        page = QWidget()
        pl = QVBoxLayout(page)
        self.lst_deck = QListWidget()
        self.lst_deck.setMinimumHeight(190)
        self.lst_deck.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.lst_deck.itemSelectionChanged.connect(self._enable)
        pl.addWidget(self.lst_deck)
        self.lbl_detail = QLabel("")
        self.lbl_detail.setWordWrap(True)
        self.lbl_detail.setObjectName("muted")
        pl.addWidget(self.lbl_detail)
        self.chk_force = QCheckBox(tr("Écraser quand même les cartes modifiées depuis"))
        pl.addWidget(self.chk_force)
        self.b_undo = QPushButton(tr("Annuler cette opération"))
        self.b_undo.clicked.connect(self.undo_op)
        pl.addWidget(self.b_undo)
        row = QHBoxLayout()
        self.b_olock = QPushButton(tr("Verrouiller"))
        self.b_olock.setToolTip(tr("Une opération verrouillée est protégée, avec les versions de cartes qu'elle cite"))
        self.b_olock.clicked.connect(lambda: self.toggle_op_lock(False))
        self.b_ounlock = QPushButton(tr("Déverrouiller"))
        self.b_ounlock.clicked.connect(lambda: self.toggle_op_lock(True))
        self.b_odel = QPushButton(tr("Supprimer"))
        self.b_odel.setToolTip(tr("Retire l'opération de la liste (les versions de chaque carte restent dans leur historique)"))
        self.b_odel.clicked.connect(self.delete_ops)
        for b in (self.b_olock, self.b_ounlock, self.b_odel):
            row.addWidget(b)
        w_ = QWidget(); w_.setLayout(row); row.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(w_)
        self.tabs.addTab(page, tr("Deck"))
        s.add(self.tabs)
        lay.addWidget(s)
        # --- limites
        s2 = Section(tr("Limites (mémoire de la session)"))
        row = QHBoxLayout()
        self.sp_versions = QSpinBox()
        self.sp_versions.setRange(2, 500)
        self.sp_ops = QSpinBox()
        self.sp_ops.setRange(1, 2000)
        row.addWidget(QLabel(tr("Versions par carte")))
        row.addWidget(self.sp_versions)
        row.addWidget(QLabel(tr("Opérations")))
        row.addWidget(self.sp_ops)
        w2 = QWidget()
        w2.setLayout(row)
        row.setContentsMargins(0, 0, 0, 0)
        s2.add(w2)
        lay.addWidget(s2)
        self.sp_versions.valueChanged.connect(self._limits)
        self.sp_ops.valueChanged.connect(self._limits)
        self._loading = False
        self.lst_deck.currentItemChanged.connect(lambda *_: self._detail())

    # ------------------------------------------------------------------
    def _limits(self, *_):
        if not self._loading:
            self.win.data.journal_limits(self.sp_versions.value(), self.sp_ops.value())
            self.refresh()

    def refresh(self, keep: bool = False):
        w = self.win
        j = w.data.journal
        self._loading = True
        self.sp_versions.setValue(j.max_versions)
        self.sp_ops.setValue(j.max_ops)
        self._loading = False
        # cette carte
        keep_c, keep_d = (set(self._sel_versions()), set(self._sel_ops())) if keep else (set(), set())
        self.lst_card.clear()
        hist = w.data.card_history(w.path) if w.path else []
        for i, v in enumerate(hist):
            it = QListWidgetItem(("🔒 " if v.get("verrou") else "") + f"{_hm(v['t'])}   {v['label']}" + (tr("   ← actuelle") if i == 0 else ""))
            it.setData(Qt.UserRole, v["id"])
            self.lst_card.addItem(it)
        self._reselect(self.lst_card, keep_c)
        self.lbl_card.setText("" if w.path else tr("Enregistrez la carte pour suivre son historique."))
        # deck
        self.lst_deck.clear()
        for op in j.history_ops():
            n = len(op["cartes"])
            it = QListWidgetItem(("🔒 " if op.get("verrou") else "") + f"{_hm(op['t'])}   {op['label']}  ({n} {tr('carte(s)')})")
            it.setData(Qt.UserRole, op["id"])
            self.lst_deck.addItem(it)
        self._reselect(self.lst_deck, keep_d)
        self._detail()
        self._enable()

    def _sel_versions(self) -> list[int]:
        return [i.data(Qt.UserRole) for i in self.lst_card.selectedItems()]

    def _sel_ops(self) -> list[int]:
        return [i.data(Qt.UserRole) for i in self.lst_deck.selectedItems()]

    @staticmethod
    def _reselect(lst, ids: set):
        """Garde la sélection après un rafraîchissement ; sinon, sélectionne le premier élément."""
        hit = [i for i in range(lst.count()) if lst.item(i).data(Qt.UserRole) in ids]
        for i in hit:
            lst.item(i).setSelected(True)
        if hit:
            lst.setCurrentRow(hit[0])
            for i in hit:
                lst.item(i).setSelected(True)
        elif lst.count():
            lst.setCurrentRow(0)

    def _enable(self):
        j = self.win.data.journal
        sel = self.lst_card.selectedItems()
        cur = self.lst_card.currentItem()
        self.b_restore.setEnabled(len(sel) == 1 and cur is not None and self.lst_card.row(cur) > 0)   # la version actuelle n'a rien à restaurer
        vs = [j.get(v) for v in self._sel_versions()]
        self.b_lock.setEnabled(any(v and not v.get("verrou") for v in vs))
        self.b_unlock.setEnabled(any(v and v.get("verrou") for v in vs))
        k = self.win.data._key_of(self.win.path) if self.win.path else None
        self.b_del.setEnabled(bool(k) and any(j.can_delete(k, v["id"]) for v in vs if v))
        ops = [j.op(o) for o in self._sel_ops()]
        self.b_undo.setEnabled(len(ops) == 1)
        self.chk_force.setEnabled(len(ops) == 1)
        self.b_olock.setEnabled(any(o and not o.get("verrou") for o in ops))
        self.b_ounlock.setEnabled(any(o and o.get("verrou") for o in ops))
        self.b_odel.setEnabled(any(o and not o.get("verrou") for o in ops))

    def toggle_lock(self, currently_locked: bool):
        j = self.win.data.journal
        for vid in self._sel_versions():
            j.set_lock(vid, not currently_locked)
        self.refresh(keep=True)

    def delete_versions(self):
        w = self.win
        j = w.data.journal
        k = w.data._key_of(w.path) if w.path else None
        ids = [v for v in self._sel_versions() if k and j.can_delete(k, v)]
        if not ids:
            return
        if QMessageBox.question(w, tr("Supprimer des versions"),
                                tr("Retirer définitivement {n} version(s) de l'historique de cette carte ?", n=len(ids)),
                                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
            return
        for v in ids:
            j.delete_version(k, v)
        self.refresh()

    def toggle_op_lock(self, currently_locked: bool):
        j = self.win.data.journal
        for oid in self._sel_ops():
            j.set_op_lock(oid, not currently_locked)
        self.refresh(keep=True)

    def delete_ops(self):
        w = self.win
        j = w.data.journal
        ids = [o for o in self._sel_ops() if j.op(o) and not j.op(o).get("verrou")]
        if not ids:
            return
        if QMessageBox.question(w, tr("Supprimer des opérations"),
                                tr("Retirer {n} opération(s) de la liste ? Les cartes ne changent pas.", n=len(ids)),
                                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
            return
        for o in ids:
            j.delete_op(o)
        self.refresh()

    def _detail(self):
        it = self.lst_deck.currentItem()
        if it is None:
            self.lbl_detail.setText(tr("Aucune opération sur plusieurs cartes pour l'instant."))
            return
        op_id = it.data(Qt.UserRole)
        try:
            plan = self.win.data.undo_preview(op_id, self.chk_force.isChecked())
        except Exception:
            self.lbl_detail.setText("")
            return
        bits = [tr("{n} carte(s) seraient restaurées", n=len(plan["restaurer"]))]
        if plan["conserver"]:
            bits.append(tr("{n} conservée(s) (modifiée(s) depuis ou version trop ancienne)", n=len(plan["conserver"])))
        if plan["deja"]:
            bits.append(tr("{n} déjà dans l'état d'avant", n=len(plan["deja"])))
        self.lbl_detail.setText(" · ".join(bits))

    # ------------------------------------------------------------------ actions
    def _confirm_dirty(self, touches_open: bool) -> bool:
        w = self.win
        if touches_open and w.dirty:
            return QMessageBox.question(w, tr("Historique"), tr("Les modifications non enregistrées de la carte ouverte seront perdues. Continuer ?"),
                                        QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes
        return True

    def restore_card(self):
        w = self.win
        it = self.lst_card.currentItem()
        if it is None or not w.path:
            return
        if not self._confirm_dirty(True):
            return
        try:
            card = w.data.restore_card_version(w.path, it.data(Qt.UserRole))
        except Exception as exc:
            afficher_erreur(w, tr("Historique"), exc)
            return
        w._thumbs.clear()
        w._load_into_ui(card, w.path)
        w.refresh_gallery()
        w._flash(tr("Carte remise dans l'état choisi (ajouté à l'historique)"))

    def undo_op(self):
        w = self.win
        it = self.lst_deck.currentItem()
        if it is None:
            return
        op_id = it.data(Qt.UserRole)
        op = w.data.journal.op(op_id)
        force = self.chk_force.isChecked()
        plan = w.data.undo_preview(op_id, force)
        if force and plan["restaurer"]:
            if QMessageBox.question(w, tr("Écraser quand même ?"),
                                    tr("{n} carte(s) seront remises dans l'état d'avant, y compris celles modifiées depuis.", n=len(plan["restaurer"])),
                                    QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) != QMessageBox.Yes:
                return
        open_key = w.data._key_of(w.path) if w.path else None
        if not self._confirm_dirty(open_key in plan["restaurer"]):
            return
        try:
            res = w.data.undo_op(op_id, force)
        except Exception as exc:
            afficher_erreur(w, tr("Historique"), exc)
            return
        w._thumbs.clear()
        if open_key in res["restaurer"]:
            if w.path and w.path.exists():
                w._load_into_ui(w.data.load_card(w.path), w.path)
            else:
                w._load_into_ui(w.data.new_card((w.card.get("style_origine") or {}).get("id")), None)
        w.refresh_gallery()
        w.refresh_history()
        msg = tr("« {l} » annulée : {n} carte(s) restaurée(s)", l=op["label"], n=len(res["restaurer"]))
        if res["conserver"]:
            msg += tr(" ; {n} conservée(s) car modifiée(s) depuis", n=len(res["conserver"]))
            QMessageBox.information(w, tr("Historique"), msg + "\n\n" + "\n".join(sorted(res["conserver"])))
        w._flash(msg)
