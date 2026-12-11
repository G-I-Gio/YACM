"""Séries de cartes (une carte par ligne d'un tableau) : réglages et portée d'un réglage."""
from __future__ import annotations

import copy

from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QVBoxLayout, QWidget, QGridLayout, QToolButton

from yacm_engine.i18n import tr
from ..couleurs_ui import AVERTISSEMENT


class SerieDialog(QDialog):
    """Lignes de la série (« Ligne 1 », « Ligne 2 »…) : un nom, et une saisie par variable
    (valeurs « A1-A9 » ou « A2;A5 », texte de ligne). Les lignes s'ajoutent et se retirent. Aperçu en direct."""

    def __init__(self, data, card: dict, parent=None):
        super().__init__(parent)
        self.data, self.card = data, card
        self.type_id = card.get("type")
        self.sd = data.serie_def(self.type_id)
        self.sid = (card.get("serie") or {}).get("id")
        info = data.serie_infos(self.sid)
        if not info:
            self.sid = None
        self.lignes = copy.deepcopy(info["lignes"]) if info else data.serie_lignes_defaut(self.type_id)
        self.vars = self.sd["variables"]
        self.setWindowTitle(tr("Série de cartes") if info else tr("Générer une série de cartes"))
        self.setMinimumWidth(720)
        lay = QVBoxLayout(self)
        intro = QLabel(tr("Une carte est créée dans le deck ouvert pour chaque valeur, à partir de la carte actuelle (le modèle). "
                          "Plage « A1-A9 », liste « A2;A5 », ou les deux « A1-A3;A7 ». Une ligne sans valeur est ignorée."))
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.grid_host)
        row = QHBoxLayout()
        b_add = QPushButton(tr("＋ Ajouter une ligne"))
        b_add.clicked.connect(self._add)
        row.addWidget(b_add)
        row.addStretch(1)
        row.addWidget(QLabel(tr("Nom de la série")))
        self.nom = QLineEdit((info or {}).get("nom") or self.sd.get("nom") or tr("Série"))
        row.addWidget(self.nom)
        lay.addLayout(row)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        self.preview = QListWidget()
        self.preview.setMaximumHeight(150)
        lay.addWidget(self.preview)
        btns = QHBoxLayout()
        btns.addStretch(1)
        self.b_ok = QPushButton(tr("Générer"))
        self.b_ok.setDefault(True)
        self.b_ok.clicked.connect(self._accept)
        b_no = QPushButton(tr("Annuler"))
        b_no.clicked.connect(self.reject)
        btns.addWidget(self.b_ok)
        btns.addWidget(b_no)
        lay.addLayout(btns)
        self._plan = None
        self._edits: list[dict] = []
        self.orphelines = "conserver"
        self._build()

    # -- lignes
    def _build(self):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._edits = []
        heads = [tr("Ligne")] + [v.get("libelle") or v["id"] for v in self.vars]
        for j, h in enumerate(heads):
            l = QLabel(h)
            l.setObjectName("muted")
            self.grid.addWidget(l, 0, j)
        for i, r in enumerate(self.lignes):
            nom = QLineEdit(r.get("nom", ""))
            nom.setMaximumWidth(150)
            nom.textChanged.connect(lambda t, r=r: r.__setitem__("nom", t))
            self.grid.addWidget(nom, i + 1, 0)
            ed = {}
            for j, v in enumerate(self.vars):
                e = QLineEdit(str((r.get("valeurs") or {}).get(v["id"], "")))
                e.setPlaceholderText(v.get("exemple", ""))
                e.textChanged.connect(lambda t, r=r, k=v["id"]: self._set(r, k, t))
                self.grid.addWidget(e, i + 1, j + 1)
                ed[v["id"]] = e
            self._edits.append(ed)
            b = QToolButton()
            b.setText("✕")
            b.setToolTip(tr("Retirer cette ligne"))
            b.clicked.connect(lambda _=False, i=i: self._remove(i))
            self.grid.addWidget(b, i + 1, len(self.vars) + 1)
        self.grid.setColumnStretch(1, 1)
        self._refresh()

    def _set(self, r, k, t):
        r.setdefault("valeurs", {})[k] = t
        self._refresh()

    def _add(self):
        self.lignes.append(self.data.serie_ligne_nouvelle(self.type_id, len(self.lignes)))
        self._build()

    def _remove(self, i):
        del self.lignes[i]
        self._build()

    def _refresh(self):
        from yacm_engine.series import SerieError
        self.preview.clear()
        try:
            self._plan = self.data.plan_series(self.type_id, self.sid, self.lignes, self.card)
        except SerieError as exc:
            self._plan = None
            self.info.setText("⚠ " + str(exc))
            self.info.setStyleSheet(f"color: {AVERTISSEMENT};")
            self.b_ok.setEnabled(False)
            return
        cartes, orph = self._plan["cartes"], self._plan["orphelines"]
        new = sum(1 for x in cartes if not x["existe"])
        self.info.setStyleSheet("")
        txt = tr("{n} carte(s) à créer", n=new) + (tr(" — {d} déjà présente(s)", d=len(cartes) - new) if len(cartes) > new else "")
        if orph:
            txt += tr(" — {o} carte(s) de la série ne correspondent plus à la saisie", o=len(orph))
        self.info.setText(txt if cartes else tr("Rien à générer : saisissez au moins une valeur."))
        for x in cartes[:60]:
            self.preview.addItem(x["nom"] + ("   " + tr("(existe)") if x["existe"] else ""))
        if len(cartes) > 60:
            self.preview.addItem(tr("… et {n} autre(s)", n=len(cartes) - 60))
        self.b_ok.setEnabled(bool(cartes) or bool(orph))

    def _accept(self):
        if self._plan and self._plan["orphelines"]:
            n = len(self._plan["orphelines"])
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Question)
            box.setWindowTitle(tr("Cartes qui ne correspondent plus"))
            box.setText(tr("{n} carte(s) de la série ne sont plus produites par la saisie. Que faire ?", n=n))
            keep = box.addButton(tr("Conserver"), QMessageBox.AcceptRole)
            regen = box.addButton(tr("Regénérer (les supprimer)"), QMessageBox.DestructiveRole)
            box.addButton(tr("Annuler"), QMessageBox.RejectRole)
            box.exec()
            c = box.clickedButton()
            if c is regen:
                self.orphelines = "regenerer"
            elif c is keep:
                self.orphelines = "conserver"
            else:
                return
        self.accept()

    def nom_serie(self) -> str:
        return self.nom.text().strip()


class SeriePorteeDialog(QDialog):
    """Une carte de série a été modifiée : appliquer à toute la série, ou à cette carte seulement ? (+ « ne plus me rappeler »)"""

    def __init__(self, n_changes: int, n_autres: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Carte d'une série"))
        lay = QVBoxLayout(self)
        l = QLabel(tr("Vous avez modifié {n} réglage(s) d'une carte qui fait partie d'une série de {m} carte(s).", n=n_changes, m=n_autres + 1))
        l.setWordWrap(True)
        lay.addWidget(l)
        self.chk = QCheckBox(tr("Ne plus me rappeler pour cette session"))
        lay.addWidget(self.chk)
        row = QHBoxLayout()
        self.choice = None
        for text, val in ((tr("Appliquer à toutes les cartes de la série"), "toutes"), (tr("Cette carte uniquement"), "seule")):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, v=val: self._pick(v))
            row.addWidget(b)
        b = QPushButton(tr("Annuler"))
        b.clicked.connect(self.reject)
        row.addWidget(b)
        lay.addLayout(row)

    def _pick(self, v):
        self.choice = v
        self.accept()
