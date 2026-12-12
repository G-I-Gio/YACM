"""Ouvrir un pack, options d'enregistrement d'une carte, corbeille."""
from __future__ import annotations

import logging
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QCursor
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QButtonGroup, QRadioButton, QVBoxLayout

from yacm_engine.i18n import tr
from ..couleurs_ui import AVERTISSEMENT
from ..confirmations import confirmer
from ..erreurs import afficher_erreur

_log = logging.getLogger("yacm")


# --- packs
class PackDialog(QDialog):
    """Choix du pack (le jeu) : fiche de chaque pack disponible, import d'un pack tiers."""

    def __init__(self, ws, parent=None, au_demarrage=True):
        super().__init__(parent)
        self.ws = ws
        self.chosen: str | None = None
        self.setWindowTitle(tr("YACM — Choisir un pack") if au_demarrage else tr("Changer de pack"))
        self.resize(820, 460)
        lay = QVBoxLayout(self)
        intro = QLabel(tr("Un pack décrit un jeu : types de cartes, styles, images, polices. Choisissez celui sur lequel travailler."))
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        lay.addWidget(intro)
        row = QHBoxLayout()
        self.lst = QListWidget()
        self.lst.setMaximumWidth(300)
        self.lst.currentRowChanged.connect(self._show)
        self.lst.itemDoubleClicked.connect(lambda *_: self._ok())
        row.addWidget(self.lst)
        self.card = QLabel()
        self.card.setWordWrap(True)
        self.card.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.card.setTextFormat(Qt.RichText)
        row.addWidget(self.card, 1)
        lay.addLayout(row, 1)
        self.chk_auto = QCheckBox(tr("Au prochain démarrage, rouvrir directement ce pack"))
        self.chk_auto.setChecked(bool(ws.config().get("pack_auto", False)))
        lay.addWidget(self.chk_auto)
        bar = QHBoxLayout()
        b_imp = QPushButton(tr("Importer un pack…"))
        b_imp.clicked.connect(self._import)
        bar.addWidget(b_imp)
        self.b_exp = QPushButton(tr("Exporter…"))
        self.b_exp.clicked.connect(self._exporter)
        bar.addWidget(self.b_exp)
        self.b_sup = QPushButton(tr("Supprimer…"))
        self.b_sup.clicked.connect(self._supprimer)
        bar.addWidget(self.b_sup)
        bar.addStretch(1)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText(tr("Ouvrir ce pack"))
        self.bb.accepted.connect(self._ok)
        self.bb.rejected.connect(self.reject)
        bar.addWidget(self.bb)
        lay.addLayout(bar)
        self._fill()

    def _fill(self, select: str | None = None):
        self.infos = self.ws.pack_infos()
        self.lst.blockSignals(True)
        self.lst.clear()
        want = select or (self.ws.pack.id if self.ws.pack else None)
        row = 0
        for i, inf in enumerate(self.infos):
            it = QListWidgetItem(f"{inf['nom']}   v{inf['version']}" + ("" if not inf["erreurs"] else "   ⚠"))
            it.setData(Qt.UserRole, inf["id"])
            if inf["erreurs"]:
                it.setForeground(QColor("#8d8576"))
            self.lst.addItem(it)
            if inf["id"] == want:
                row = i
        self.lst.blockSignals(False)
        self.lst.setCurrentRow(row if self.infos else -1)
        self._show(self.lst.currentRow())

    def _show(self, i):
        ok = 0 <= i < len(self.infos)
        self.bb.button(QDialogButtonBox.Ok).setEnabled(ok and not self.infos[i]["erreurs"])
        self.b_exp.setEnabled(ok)
        self.b_sup.setEnabled(ok and self.infos[i]["installe_par_utilisateur"] and self.infos[i]["id"] != (self.ws.pack.id if self.ws.pack else None))
        self.b_sup.setToolTip("" if ok and self.infos[i]["installe_par_utilisateur"] else tr("Un pack fourni avec YACM ne se supprime pas."))
        if ok and self.infos[i]["installe_par_utilisateur"] and not self.b_sup.isEnabled():
            self.b_sup.setToolTip(tr("Ce pack est ouvert : ouvrez-en un autre avant de le supprimer."))
        if not ok:
            self.card.setText(tr("Aucun pack disponible. Importez-en un."))
            return
        inf = self.infos[i]
        html = f"<h2 style='color:#c9a24b'>{inf['nom']}</h2>"
        if inf["description"]:
            html += f"<p>{inf['description']}</p>"
        w, h = inf["format"]
        html += (f"<p>{tr('Version')} <b>{inf['version']}</b>" + (f" · {inf['auteur']}" if inf["auteur"] else "") + "<br>"
                 f"{tr('{n} type(s) de cartes', n=inf['types'])} · {tr('{n} variante(s)', n=inf['variantes'])} · {tr('{n} style(s)', n=inf['styles'])} · {w} × {h} px<br>"
                 + (tr("Installé par vous") if inf["installe_par_utilisateur"] else tr("Fourni avec YACM")) + "</p>")
        if inf["erreurs"]:
            html += "<p style='color:" + AVERTISSEMENT + "'>" + tr("Ce pack contient des erreurs :") + "<br>• " + "<br>• ".join(inf["erreurs"][:8]) + "</p>"
        self.card.setText(html)

    def _import(self):
        menu = QMenu(self)
        a_dir = menu.addAction(tr("Un dossier de pack…"))
        menu.addAction(tr("Une archive .zip…"))
        r = menu.exec(QCursor.pos())
        if r is None:
            return
        if r == a_dir:
            src = QFileDialog.getExistingDirectory(self, tr("Dossier du pack"))
        else:
            src, _ = QFileDialog.getOpenFileName(self, tr("Archive de pack"), "", "Zip (*.zip)")
        if not src:
            return
        replace = False
        while True:
            try:
                pid = self.ws.install_pack(src, replace=replace)
                break
            except FileExistsError as exc:
                if not confirmer(self, tr("Pack déjà installé"), tr("Le pack « {p} » est déjà installé par vous. Le remplacer ?", p=str(exc))):
                    return
                replace = True
            except Exception as exc:
                _log.exception("exception rattrapée")
                afficher_erreur(self, tr("Import impossible"), exc)
                return
        self._fill(select=pid)

    def _exporter(self):
        i = self.lst.currentRow()
        if not 0 <= i < len(self.infos):
            return
        inf = self.infos[i]
        f, _ = QFileDialog.getSaveFileName(self, tr("Exporter le pack"), f"{inf['id']}.zip", "Zip (*.zip)")
        if not f:
            return
        try:
            self.ws.export_pack(inf["id"], f)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Export impossible"), exc)
            return
        QMessageBox.information(self, tr("Exporter le pack"), tr("Pack « {p} » exporté. « Importer un pack… » sait le relire.", p=inf["nom"]))

    def _supprimer(self):
        i = self.lst.currentRow()
        if not 0 <= i < len(self.infos):
            return
        inf = self.infos[i]
        from yacm_engine import gestion_packs
        taille = gestion_packs.donnees(self.ws.user, inf["id"])
        box = QMessageBox(QMessageBox.Warning, tr("Supprimer le pack"), tr("Supprimer le pack « {p} » ? Les cartes et les projets restent, mais ne s'ouvriront plus sans lui.", p=inf["nom"]), QMessageBox.Yes | QMessageBox.Cancel, self)
        box.setDefaultButton(QMessageBox.Cancel)
        case = QCheckBox(tr("Supprimer aussi mes données de ce pack (types, styles, collections, images : {k} Ko)", k=max(1, taille // 1024)))
        if taille:
            box.setCheckBox(case)
        if box.exec() != QMessageBox.Yes:
            return
        try:
            res = self.ws.delete_pack(inf["id"], case.isChecked() and taille > 0)
        except (ValueError, OSError) as exc:
            afficher_erreur(self, tr("Suppression impossible"), exc)
            return
        if res["livre"]:
            QMessageBox.information(self, tr("Supprimer le pack"), tr("Le pack livré avec YACM du même nom reprend sa place."))
        self._fill()

    def _ok(self):
        i = self.lst.currentRow()
        if not (0 <= i < len(self.infos)) or self.infos[i]["erreurs"]:
            return
        self.chosen = self.infos[i]["id"]
        self.ws.set_config("pack_auto", self.chk_auto.isChecked())
        self.accept()


class SaveOptionsDialog(QDialog):
    """Que mettre dans le fichier : seulement les cartes, ou aussi le pack (fichier autonome, comme un fichier de projet d'éditeur d'images) ?"""

    def __init__(self, ws, titre: str, parent=None, cible=None, projet_possible=True):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        self.cibles = {}
        self._g_cibles, self._g_radios = QButtonGroup(self), QButtonGroup(self)       # deux questions, deux groupes : sans cela, des boutons radio de même parent s'excluent tous entre eux
        if cible is not None:                                    # « Enregistrer sous » : carte seule ou projet entier
            lay.addWidget(QLabel(tr("Que voulez-vous enregistrer ?")))
            for key, text in (("carte", tr("La carte en cours seule (.yacmcard)")), ("projet", tr("Tout le projet (.yacmdeck)"))):
                r = QRadioButton(text)
                r.setChecked(key == cible and (key == "carte" or projet_possible))
                r.setEnabled(key == "carte" or projet_possible)
                self.cibles[key] = r
                self._g_cibles.addButton(r)
                lay.addWidget(r)
            if not any(r.isChecked() for r in self.cibles.values()):
                self.cibles["carte"].setChecked(True)
            lay.addSpacing(8)
        lab = QLabel(tr("Que mettre dans le fichier avec les cartes ? Le pack utilisé est « {p} ».", p=ws.pack.nom))
        lab.setWordWrap(True)
        lay.addWidget(lab)
        cur = ws.config().get("embarque", "minimal")
        self.radios = {}
        for key, text, note in (
                ("minimal", tr("Minimal (par défaut)"), tr("Les cartes, avec les images qu'elles utilisent et seulement les types, styles et polices dont elles ont besoin. "
                                                           "Léger : le fichier s'ouvre et s'affiche à l'identique partout, mais ne permet pas de créer d'autres types de cartes.")),
                ("complet", tr("Complet"), tr("Tout le pack (types, styles, images, polices) : le fichier s'ouvre et "
                                              "se modifie partout, même sans le pack installé. Plus lourd."))):
            r = QRadioButton(text)
            r.setChecked(key == cur)
            self.radios[key] = r
            self._g_radios.addButton(r)
            lay.addWidget(r)
            n = QLabel(note)
            n.setWordWrap(True)
            n.setObjectName("muted")
            n.setContentsMargins(24, 0, 0, 6)
            lay.addWidget(n)
        if not any(r.isChecked() for r in self.radios.values()):
            self.radios["minimal"].setChecked(True)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.ws = ws

    def cible_choisie(self) -> str:
        return next((k for k, r in self.cibles.items() if r.isChecked()), "carte")

    def choice(self) -> str:
        key = next((k for k, r in self.radios.items() if r.isChecked()), "minimal")
        self.ws.set_config("embarque", key)
        return key


# --- bibliothèque de projets
class CorbeilleDialog(QDialog):
    """Decks supprimés : restaurer, supprimer définitivement, vider. `restaure` = slug du dernier deck restauré (ou None)."""

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.data = data
        self.restaure: str | None = None
        self.setWindowTitle(tr("Corbeille"))
        self.resize(560, 380)
        lay = QVBoxLayout(self)
        self.lbl = QLabel("")
        self.lbl.setObjectName("muted")
        self.lbl.setWordWrap(True)
        lay.addWidget(self.lbl)
        self.liste = QListWidget()
        self.liste.itemSelectionChanged.connect(self._maj)
        lay.addWidget(self.liste, 1)
        row = QHBoxLayout()
        self.b_rest = QPushButton(tr("Restaurer"))
        self.b_del = QPushButton(tr("Supprimer définitivement…"))
        self.b_vide = QPushButton(tr("Vider la corbeille…"))
        b_close = QPushButton(tr("Fermer"))
        self.b_rest.clicked.connect(self._restaurer)
        self.b_del.clicked.connect(self._supprimer)
        self.b_vide.clicked.connect(self._vider)
        b_close.clicked.connect(self.accept)
        for b in (self.b_rest, self.b_del, self.b_vide):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(b_close)
        lay.addLayout(row)
        self.remplir()

    def _cur(self):
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it is not None else None

    def remplir(self):
        self.liste.clear()
        for d in self.data.corbeille():
            date = time.strftime("%d/%m/%Y %H:%M", time.localtime(d["supprime"]))
            it = QListWidgetItem(tr("{n} — {c} carte(s) — supprimé le {d}", n=d["nom"], c=d["cartes"], d=date))
            it.setData(Qt.UserRole, d)
            self.liste.addItem(it)
        if self.liste.count():
            self.liste.setCurrentRow(0)
        jours = self.data.config().get("corbeille_jours", self.data.CORBEILLE_JOURS)
        self.lbl.setText(tr("La corbeille est vide.") if not self.liste.count() else tr("Les decks sont conservés {j} jours, puis supprimés définitivement.", j=jours))
        self._maj()

    def _maj(self):
        d = self._cur()
        for b in (self.b_rest, self.b_del):
            b.setEnabled(d is not None)
        self.b_vide.setEnabled(self.liste.count() > 0)

    def _restaurer(self):
        d = self._cur()
        if d is None:
            return
        try:
            self.restaure = self.data.restaurer_projet(d["id"])
        except Exception as exc:
            _log.exception("exception rattrapée")
            afficher_erreur(self, tr("Restauration impossible"), exc)
        self.remplir()

    def _supprimer(self):
        d = self._cur()
        if d is None:
            return
        if QMessageBox.question(self, tr("Supprimer définitivement"), tr("Supprimer définitivement « {n} » ?\nCette action est irréversible.", n=d["nom"]),
                                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes:
            self.data.supprimer_definitivement(d["id"])
            self.remplir()

    def _vider(self):
        n = self.liste.count()
        if n and QMessageBox.question(self, tr("Vider la corbeille"), tr("Supprimer définitivement les {n} deck(s) de la corbeille ?\nCette action est irréversible.", n=n),
                                      QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel) == QMessageBox.Yes:
            self.data.vider_corbeille()
            self.remplir()
