"""Éditeur des monstres de la fiche : 1 ou 2 monstres (stats, pièce d'or, jets pour toucher)."""
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from wqcards.i18n import tr
from wqcards.interface import FW
from wqcards.monster_ui import MonsterEditor
from wqcards.widgets import Section


class Monstres(FW):
    def __init__(self, ctx):
        super().__init__(ctx)
        self.maxi = int(ctx.params.get("max", 2))
        self.widget = QWidget()
        v = QVBoxLayout(self.widget)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(12)
        self.eds, self.secs = [], []
        for i in range(self.maxi):
            sec = Section(tr("Monstre {n}", n=i + 1))
            ed = MonsterEditor(ctx.data)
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

    def load(self, card):
        mons = card.get("monstres") or [self.ctx.data.new_monster()]
        card.setdefault("monstres", mons)
        for i, (ed, sec) in enumerate(zip(self.eds, self.secs)):
            ed.set_monster(mons[i] if i < len(mons) else None)
            sec.setVisible(i < len(mons))
        self.btn_add.setVisible(len(mons) < self.maxi)
        self.btn_del.setVisible(len(mons) > 1)

    def apply(self, card):
        n = len(card.get("monstres") or [1])
        card["monstres"] = [self.eds[i].get() for i in range(n)]

    def _add(self):
        win = self.ctx.win
        mons = win.card.setdefault("monstres", [self.ctx.data.new_monster()])
        if len(mons) < self.maxi:
            mons.append(self.ctx.data.new_monster())
            win.commit()
            win.sync_ui()

    def _del(self):
        win = self.ctx.win
        mons = win.card.get("monstres") or []
        if len(mons) > 1:
            mons.pop()
            win.commit()
            win.sync_ui()

    def set_states(self, el):
        self.visible = True
        for ed in self.eds:
            ed.set_parts(el.get("stats", "non") != "non", el.get("or", "non"))


def creer(nom, ctx):
    return Monstres(ctx)
