"""Éditeur de dégradé : barre et liste des repères, couleur choisie sur place, outils, annuler / rétablir, « Partir de… », fiche (nom, groupe, étiquettes) et enregistrement
dans la bibliothèque."""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QCheckBox, QCompleter, QDialog, QDoubleSpinBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout)

from yacm_engine import degrade_edition as ed
from yacm_engine import recherche_palette as rech
from yacm_engine.i18n import tr

from . import nom_pris
from .apercus import SamplePreview
from .panneau_couleur import PanneauCouleur
from .stopbar import StopBar

__all__ = ["StopBar", "GradientDialog"]


class GradientDialog(QDialog):
    """Éditeur de dégradé. `mode` : « nouveau » (enregistré d'office dans mes dégradés), « copie » (modification d'un dégradé appliqué : non enregistré
    sauf demande), « bibliotheque » (modification d'un de mes dégradés de la bibliothèque : remplacé sur place). `cible_id` = le dégradé de la
    bibliothèque dont on part (s'il y en a un) : un dégradé du pack ou d'un fichier n'est jamais écrasé, une copie porte un nom « … (perso) »."""

    def __init__(self, data, peinture: dict, parent=None, mode: str = "nouveau", cible_id: str | None = None):
        super().__init__(parent)
        self.data, self.mode, self.cible_id = data, mode, cible_id
        self.origine = (data.degrades.get(cible_id) or {}).get("_origine") if cible_id else None
        peinture = copy.deepcopy(peinture)
        if mode == "copie" and self.origine in ("DATA", "FICHIER") and peinture.get("nom"):
            peinture["nom"] = tr("{n} (perso)", n=peinture["nom"])
        self.setWindowTitle(tr("Éditeur de dégradé"))
        self.setMinimumSize(820, 600)
        self.value = copy.deepcopy(peinture)
        self.stops = self.value["stops"]
        self.histo = ed.Historique(self.stops)
        lay = QVBoxLayout(self)
        lay.addLayout(self._corps(), 1)
        lay.addLayout(self._outils())
        lay.addLayout(self._fiche())
        lay.addLayout(self._pied())
        QShortcut(QKeySequence.Undo, self, self.annuler)
        QShortcut(QKeySequence.Redo, self, self.retablir)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)                              # Entrée dans un champ (code couleur, position, nom…) valide le champ, jamais la fenêtre
        self._remplir_liste()
        self._sel(0)

    # ------------------------------------------------------------------ construction
    def _corps(self) -> QHBoxLayout:
        corps = QHBoxLayout()
        self.bar = StopBar(self.stops)
        self.bar.changed.connect(self._changed)
        self.bar.selectionChanged.connect(self._sel)
        self.bar.released.connect(self._noter)
        corps.addWidget(self.bar)
        liste = QVBoxLayout()
        liste.addWidget(QLabel(tr("Repères")))
        self.liste = QListWidget()
        self.liste.setMaximumWidth(210)
        self.liste.currentRowChanged.connect(self._ligne_choisie)
        liste.addWidget(self.liste, 1)
        rang = QHBoxLayout()
        self.b_dup, self.b_del = QPushButton(tr("Dupliquer le repère")), QPushButton(tr("Supprimer le repère"))
        self.b_dup.clicked.connect(self._dupliquer_repere)
        self.b_del.clicked.connect(self._del)
        for b in (self.b_dup, self.b_del):
            rang.addWidget(b)
        liste.addLayout(rang)
        corps.addLayout(liste)
        droite = QVBoxLayout()
        self.sample = SamplePreview(lambda: self.value)
        droite.addWidget(self.sample, 1)
        info = QLabel(tr("Le haut de la barre = le haut des lettres. Cliquez sur la barre pour ajouter un repère, glissez pour le déplacer."))
        info.setObjectName("muted")
        info.setWordWrap(True)
        droite.addWidget(info)
        pos = QHBoxLayout()
        pos.addWidget(QLabel(tr("Position :")))
        self.sp_pos = QDoubleSpinBox()
        self.sp_pos.setRange(0, 100)
        self.sp_pos.setSuffix(" %")
        self.sp_pos.valueChanged.connect(self._pos_edit)
        self.sp_pos.editingFinished.connect(self._noter)
        pos.addWidget(self.sp_pos)
        pos.addStretch()
        droite.addLayout(pos)
        self.couleur = PanneauCouleur(self.data)
        self.couleur.choisie.connect(self._couleur_choisie)
        droite.addWidget(self.couleur)
        corps.addLayout(droite, 1)
        return corps

    def _outils(self) -> QHBoxLayout:
        rang = QHBoxLayout()
        self.b_annuler, self.b_retablir = QPushButton(tr("Annuler")), QPushButton(tr("Rétablir"))
        self.b_annuler.clicked.connect(self.annuler)
        self.b_retablir.clicked.connect(self.retablir)
        rang.addWidget(self.b_annuler)
        rang.addWidget(self.b_retablir)
        for texte, fn in ((tr("Inverser"), ed.inverser), (tr("Répartir"), ed.repartir), (tr("Miroir"), ed.miroir)):
            b = QPushButton(texte)
            b.clicked.connect(lambda _=False, f=fn: self._outil(f))
            rang.addWidget(b)
        self.b_partir = QPushButton(tr("Partir de…"))
        self.b_partir.clicked.connect(self._partir_de)
        rang.addWidget(self.b_partir)
        rang.addStretch()
        return rang

    def _fiche(self) -> QHBoxLayout:
        """Nom, groupe et étiquettes (avec complétion sur ce qui existe déjà)."""
        src = self.data.degrades.get(self.cible_id) or {} if self.cible_id else {}
        rang = QHBoxLayout()
        rang.addWidget(QLabel(tr("Nom :")))
        self.ed_name = QLineEdit(self.value.get("nom", tr("Mon dégradé")))
        rang.addWidget(self.ed_name, 2)
        rang.addWidget(QLabel(tr("Groupe :")))
        self.ed_groupe = QLineEdit(rech.groupe_valide(src.get("groupe")))
        groupes = sorted({rech.groupe_valide(e.get("groupe")) for e in self.data.degrades.values()} - {""}, key=rech.normaliser)
        self.ed_groupe.setCompleter(QCompleter(groupes, self.ed_groupe))
        rang.addWidget(self.ed_groupe, 1)
        rang.addWidget(QLabel(tr("Étiquettes :")))
        self.ed_tags = QLineEdit(", ".join(rech.etiquettes_valides(src.get("tags"))))
        self.ed_tags.setPlaceholderText(tr("séparées par des virgules"))
        self.ed_tags.setCompleter(QCompleter([t for t, _ in self.data.etiquettes_connues_degrades()], self.ed_tags))
        rang.addWidget(self.ed_tags, 2)
        return rang

    def _pied(self) -> QHBoxLayout:
        rang = QHBoxLayout()
        self.chk_save = QCheckBox(tr("Enregistrer dans mes dégradés"))
        self._regler_case_enregistrer()
        self.chk_save.toggled.connect(lambda *_: self._texte_ok())
        rang.addWidget(self.chk_save)
        rang.addStretch()
        self.b_ok = QPushButton()
        self.b_ok.clicked.connect(self.accept)
        annuler = QPushButton(tr("Annuler les modifications"))
        annuler.clicked.connect(self.reject)
        rang.addWidget(self.b_ok)
        rang.addWidget(annuler)
        self._texte_ok()
        return rang

    def _texte_ok(self) -> None:
        """Le bouton principal dit ce qu'il fait : enregistrer dans la bibliothèque, ou appliquer à la carte."""
        if self.mode == "bibliotheque" or self.chk_save.isChecked():
            self.b_ok.setText(tr("Enregistrer") if self.mode == "bibliotheque" else tr("Enregistrer et appliquer"))
        else:
            self.b_ok.setText(tr("Appliquer à la carte"))

    # ------------------------------------------------------------------ repères
    def _remplir_liste(self) -> None:
        self.liste.blockSignals(True)
        self.liste.clear()
        for i in sorted(range(len(self.stops)), key=lambda k: self.stops[k]["pos"]):
            st = self.stops[i]
            pm = QPixmap(16, 16)
            pm.fill(QColor(st["couleur"]))
            it = QListWidgetItem(QIcon(pm), f"{st['couleur']}   {st['pos'] * 100:.1f} %")
            it.setData(Qt.UserRole, i)
            self.liste.addItem(it)
            if i == self.bar.sel:
                self.liste.setCurrentItem(it)
        self.liste.blockSignals(False)

    def _ligne_choisie(self, row: int) -> None:
        it = self.liste.item(row)
        if it is not None:
            self.bar.sel = it.data(Qt.UserRole)
            self._sel(self.bar.sel, relister=False)

    def _changed(self) -> None:
        self.sample.update()
        self._sel(self.bar.sel)

    def _sel(self, i: int, relister: bool = True) -> None:
        if i >= len(self.stops):
            return
        st = self.stops[i]
        self.sp_pos.blockSignals(True)
        self.sp_pos.setValue(st["pos"] * 100)
        self.sp_pos.blockSignals(False)
        self.couleur.definir(st["couleur"])
        if relister:
            self._remplir_liste()
        self.b_del.setEnabled(len(self.stops) > 2)
        self.b_dup.setEnabled(len(self.stops) < ed.MAX_REPERES)
        self.b_annuler.setEnabled(self.histo.peut_annuler())
        self.b_retablir.setEnabled(self.histo.peut_retablir())
        self.bar.update()

    def _noter(self) -> None:
        """Une modification est finie : l'état entre dans l'historique."""
        self.histo.noter(self.stops)
        self._sel(self.bar.sel)

    def _couleur_choisie(self, c: str) -> None:
        self.stops[self.bar.sel]["couleur"] = c
        self.sample.update()
        self._noter()

    def _pos_edit(self, v: float) -> None:
        self.stops[self.bar.sel]["pos"] = round(v / 100, 3)
        self.sample.update()
        self.bar.update()

    def _del(self) -> None:
        if len(self.stops) > 2:
            del self.stops[self.bar.sel]
            self.bar.sel = 0
            self.sample.update()
            self._noter()

    def _dupliquer_repere(self) -> None:
        i = ed.dupliquer(self.stops, self.bar.sel)
        if i >= 0:
            self.bar.sel = i
            self.sample.update()
            self._noter()

    def _outil(self, fn) -> None:
        fn(self.stops)
        self.sample.update()
        self._noter()

    def _restaurer(self, etat: list | None) -> None:
        if etat is not None:
            self.stops[:] = etat
            self.bar.sel = min(self.bar.sel, len(self.stops) - 1)
            self.sample.update()
            self._sel(self.bar.sel)

    def annuler(self) -> None:
        self._restaurer(self.histo.annuler())

    def retablir(self) -> None:
        self._restaurer(self.histo.retablir())

    def _partir_de(self) -> None:
        """Remplace les repères par ceux d'un dégradé de la bibliothèque (on peut annuler)."""
        from .palettes_dialog import PalettesDialog
        dlg = PalettesDialog(self.data, self, mode="choix")
        if dlg.exec() and dlg.choix() in self.data.degrades:
            self.stops[:] = copy.deepcopy(self.data.degrades[dlg.choix()]["stops"])
            self.bar.sel = 0
            self.sample.update()
            self._noter()

    def _regler_case_enregistrer(self):
        """La case « Enregistrer… » : cochée sauf pour une copie ; absente en mode bibliothèque ou si le pack interdit de créer ses propres dégradés (il ne vaut alors que pour la carte)."""
        permis = self.data.peut_ajouter("degrades")
        self.chk_save.setChecked(self.mode != "copie" and permis)
        self.chk_save.setVisible(self.mode != "bibliotheque" and permis)

    def result_value(self) -> dict:
        """Le dégradé tel qu'appliqué à la carte : lié (`ref`) à celui de la bibliothèque qu'il suit, sans lien si c'est « seulement cette carte »."""
        v = copy.deepcopy(self.value)
        v["nom"] = self.ed_name.text().strip() or tr("Mon dégradé")
        v["stops"] = sorted(v["stops"], key=lambda s: s["pos"])
        v.pop("ref", None)
        if getattr(self, "saved_id", None) and (self.data.degrades.get(self.saved_id) or {}).get("_origine") == "USERDATA":
            v["ref"] = self.saved_id
        return v

    def meta(self) -> dict:
        """Groupe et étiquettes de la fiche, tels qu'enregistrés avec le dégradé."""
        return {"groupe": self.ed_groupe.text(), "tags": self.ed_tags.text().split(",")}

    def _portee(self) -> str | None:
        """Modification d'un de mes dégradés depuis une carte : « toutes » (il change pour toutes les cartes qui l'utilisent), « carte » (copie détachée),
        « nouveau » (un autre dégradé à moi) ; None si annulé. Le projet ouvert dit combien de cartes sont concernées."""
        n = len(self.data.cartes_utilisant(self.cible_id))
        nom = (self.data.degrades.get(self.cible_id) or {}).get("nom", "")
        box = QMessageBox(QMessageBox.Question, tr("Modifier le dégradé"), tr("« {n} » est dans vos dégradés.", n=nom), parent=self)
        if n:
            box.setInformativeText(tr("{k} carte(s) de ce projet l'utilisent.", k=n))
        b_all = box.addButton(tr("Pour toutes les cartes") if n else tr("Remplacer l'ancien"), QMessageBox.AcceptRole)
        b_one = box.addButton(tr("Seulement cette carte"), QMessageBox.AcceptRole)
        b_new = box.addButton(tr("Créer un nouveau dégradé"), QMessageBox.AcceptRole) if self.data.peut_ajouter("degrades") else None
        box.addButton(tr("Annuler"), QMessageBox.RejectRole)
        box.exec()
        return {b_all: "toutes", b_one: "carte", b_new: "nouveau"}.get(box.clickedButton())

    def _enregistrer(self, v: dict, did: str | None) -> bool:
        """Enregistre dans la bibliothèque (remplacement de `did` ou nouveau dégradé) ; faux si l'utilisateur renonce ou veut changer le nom (la fenêtre reste ouverte)."""
        fait, self.saved_id = nom_pris.enregistrer(self, self.data, v["nom"], lambda nom, remp: self.data.save_degrade(v, nom, did, remp, self.meta()))
        return fait

    def accept(self):
        v = self.result_value()
        if self.mode == "bibliotheque":
            if not self._enregistrer(v, self.cible_id):
                return
            self.data.propager_degrade(self.saved_id)                        # modification explicite de la bibliothèque : tout ce qui la référence suit
        elif self.mode == "copie" and self.origine == "USERDATA":
            portee = self._portee()
            if portee is None:
                return
            if portee == "toutes":
                if not self._enregistrer(v, self.cible_id):
                    return
                self.data.propager_degrade(self.saved_id)
            elif portee == "nouveau" and not self._enregistrer(v, None):
                return
        elif self.chk_save.isChecked() and not self._enregistrer(v, None):
            return
        super().accept()
