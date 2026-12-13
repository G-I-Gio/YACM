"""Aide › « Exporter un diagnostic… » : archive du rapport système (voir `yacm_app.diagnostic`)."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication, QFileDialog, QProgressDialog

from yacm_engine import render_card
from yacm_engine.i18n import tr

from .. import debug
from ..diagnostic import bench, commandes, consentement, dialogues, export, perf, rapport
from ..erreurs import afficher_erreur

_log = logging.getLogger("yacm.diagnostic")


class DiagnosticMixin:
    def showEvent(self, e):
        super().showEvent(e)
        perf.jalon("fenêtre principale affichée")

    def _mesurer_performances(self) -> dict:
        """Chronomètre le rendu de la carte affichée et le dessin d'une image plein écran ; le résultat de `bench.mesurer`."""
        ecran = self.screen().size() if self.screen() else self.size()
        cible = QImage(ecran, QImage.Format_ARGB32_Premultiplied)
        image = render_card(self.card, self.data.pack, scale=1.0)

        def dessiner():
            p = QPainter(cible)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(cible.rect(), image)
            p.end()
        suivi = QProgressDialog(tr("Mesure des performances…"), tr("Annuler"), 0, 100, self)
        suivi.setWindowModality(Qt.WindowModal)
        suivi.setMinimumDuration(0)

        def progression(fraction: float) -> bool:
            suivi.setValue(int(fraction * 100))
            QApplication.processEvents()
            return not suivi.wasCanceled()
        try:
            return bench.mesurer(lambda: render_card(self.card, self.data.pack, scale=1.0), dessiner, f"{ecran.width()}×{ecran.height()}", progression=progression)
        finally:
            suivi.close()

    def _consentement_commandes(self) -> str:
        """« autorise », « refuse » ou « annule » (une seule question par session, sauf choix mémorisé)."""
        return consentement.obtenir(self.data, lambda prevues: dialogues.demander_consentement(self, prevues))

    def _construire_diagnostic(self, mesurer: bool, choix: str) -> dict:
        resultats = commandes.executer(choix == "autorise")
        mesures = self._mesurer_performances() if mesurer else None
        return rapport.construire(QApplication.instance(), self, self.data, commandes=resultats, mesures=mesures)

    def action_exporter_diagnostic(self, *_):
        journal = debug.chemin_journal()
        dlg = dialogues.DialogueExport(self, journal is not None)
        dlg.bouton_apercu.clicked.connect(lambda: dlg.montrer_apercu(rapport.en_texte(rapport.construire(QApplication.instance(), self, self.data))))
        if not dlg.exec():
            return
        choix = self._consentement_commandes()
        if choix == "annule":
            return
        chemin, _ = QFileDialog.getSaveFileName(self, tr("Exporter un diagnostic"), str(Path.home() / export.nom_par_defaut()), tr("Archive zip (*.zip)"))
        if not chemin:
            return
        try:
            donnees = self._construire_diagnostic(dlg.case_mesure.isChecked(), choix)
            fin = export.fin_du_journal(journal) if dlg.case_journal.isChecked() else None
            export.ecrire_archive(chemin, export.contenu(donnees, fin))
        except OSError as e:
            afficher_erreur(self, tr("Exporter un diagnostic"), e)
            return
        _log.info("diagnostic exporté : %s", chemin)
        self._flash(tr("Diagnostic exporté : {f}", f=Path(chemin).name))
