"""Bloc « Série » en haut de l'onglet Contenu : visible seulement pour un type qui déclare une série (serie_def)."""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QToolButton

from yacm_engine.i18n import tr
from .widgets import Section


class SerieBox(Section):
    def __init__(self, win):
        super().__init__(tr("Série"))
        self.win = win
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        self.add(self.lbl)
        self.b_gen = QPushButton("")
        self.b_gen.clicked.connect(lambda: self.win.action_series())
        self.add(self.b_gen)
        row = QHBoxLayout()
        self.b_realign = QPushButton(tr("Remettre en conformité"))
        self.b_realign.setToolTip(tr("Efface les réglages propres à cette carte et reprend ceux de la série (la valeur D et la partie sont conservées)"))
        self.b_realign.clicked.connect(lambda: self.win.action_realign_series())
        self.b_export = QPushButton(tr("Exporter en PNG…"))
        self.b_export.setToolTip(tr("Exporte toutes les cartes de la série (D34.png, D34_PART_1.png…)"))
        self.b_export.clicked.connect(lambda: self.win.action_export_series())
        row.addWidget(self.b_realign)
        row.addWidget(self.b_export)
        self.row = QHBoxLayout()
        self.row_w = self.add_row(row)
        self.lbl_ecarts = QLabel("")
        self.lbl_ecarts.setWordWrap(True)
        self.b_detail = QToolButton()
        self.b_detail.setText(tr("Détail ▾"))
        self.b_detail.setPopupMode(QToolButton.InstantPopup)
        er = QHBoxLayout()
        er.addWidget(self.lbl_ecarts, 1)
        er.addWidget(self.b_detail)
        self.ecarts_w = self.add_row(er)
        self.lbl_portee = QLabel("")
        self.b_portee = QToolButton()
        self.b_portee.setText(tr("Réinitialiser"))
        self.b_portee.clicked.connect(self._reset_portee)
        pr = QHBoxLayout()
        pr.addWidget(self.lbl_portee, 1)
        pr.addWidget(self.b_portee)
        self.portee_w = self.add_row(pr)

    def add_row(self, layout):
        from PySide6.QtWidgets import QWidget
        w = QWidget()
        w.setLayout(layout)
        layout.setContentsMargins(0, 0, 0, 0)
        self.add(w)
        return w

    def _reset_portee(self):
        self.win.data.serie_portee = None
        self.refresh()

    def _names(self, type_id) -> dict:
        out = {}
        for inst in self.win.data.instances(type_id):
            for sp in list(inst["champs"]) + list(inst["styles"]):
                if sp.get("lie"):
                    out[sp["lie"]] = f'{inst.get("nom") or inst["id"]} — {sp.get("libelle") or sp.get("cle")}'.replace("{nom}", inst.get("nom") or "")
        return out

    def refresh(self):
        data, card = self.win.data, self.win.card
        sd = data.serie_def(card.get("type"))
        self.setVisible(sd is not None)
        if sd is None:
            return
        meta = card.get("serie") or {}
        info = data.serie_infos(meta.get("id")) if meta.get("id") else None
        member = info is not None
        if member:
            n = len(data.serie_members(meta["id"]))
            vs = " · ".join(str(v) for v in (meta.get("vars") or {}).values())
            self.lbl.setText(tr("Série « {nom} » · {n} carte(s) · cette carte : {v}", nom=info.get("nom", ""), n=n, v=vs))
            self.b_gen.setText(tr("Ajuster les lignes de la série…"))
        else:
            self.lbl.setText(tr("Cette carte ne fait pas partie d'une série."))
            self.b_gen.setText(tr("Générer une série à partir de cette carte…"))
        self.row_w.setVisible(member)
        ec = [k for k in (meta.get("ecarts") or []) if k.startswith("valeurs:")] if member else []
        self.ecarts_w.setVisible(bool(ec))
        if ec:
            self.lbl_ecarts.setText(tr("{n} réglage(s) propre(s) à cette carte", n=len(ec)))
            names = self._names(card.get("type"))
            m = QMenu(self.b_detail)
            for k in ec:
                a = m.addAction(tr("Rendre à la série : {n}", n=names.get(k[8:], k[8:])))
                a.triggered.connect(lambda _=False, k=k: self.win.action_release_series(k))
            self.b_detail.setMenu(m)
        p = data.serie_portee
        self.portee_w.setVisible(bool(p))
        if p:
            self.lbl_portee.setText(tr("Enregistrement : toujours « {c} » pour cette session",
                                       c=tr("Appliquer à toutes les cartes") if p == "toutes" else tr("Cette carte uniquement")))
