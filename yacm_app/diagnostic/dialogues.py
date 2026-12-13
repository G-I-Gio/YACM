"""Fenêtres du diagnostic : consentement aux commandes externes, et export. Aucune logique ici : `consentement`, `export`, `bench` et `rapport` décident."""
from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QVBoxLayout

from yacm_engine.i18n import tr, tr_marque


def texte_commandes(commandes) -> str:
    """Les commandes, une par ligne, avec leur raison : exactement ce qui serait lancé."""
    return "\n\n".join(f"{c.ligne}\n    {tr_marque(c.pourquoi)}  ({tr('délai maximum : {s} s', s=int(c.delai_s))})" for c in commandes)


def demander_consentement(parent, commandes) -> tuple[str, bool]:
    """Demande l'autorisation de lancer les commandes : (« autorise » | « refuse » | « annule », mémoriser ?)."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(tr("Diagnostic : commandes externes"))
    dlg.setMinimumWidth(560)
    lay = QVBoxLayout(dlg)
    intro = QLabel(tr("Pour compléter le diagnostic, YACM peut lancer les programmes ci-dessous, fournis par votre système. "
                      "Ils ne font que lire des informations, sans droits d'administrateur : rien n'est modifié, rien n'est envoyé sur Internet, "
                      "et le résultat reste dans le rapport local. Sans eux, le rapport est un peu moins précis."))
    intro.setWordWrap(True)
    lay.addWidget(intro)
    liste = QPlainTextEdit(texte_commandes(commandes))
    liste.setReadOnly(True)
    liste.setMinimumHeight(110)
    lay.addWidget(liste)
    retenir = QCheckBox(tr("Se souvenir de mon choix"))
    retenir.setToolTip(tr("Sinon, la question est reposée une fois par session. Elle l'est aussi si la liste des commandes change."))
    lay.addWidget(retenir)
    boutons = QDialogButtonBox()
    choix = ["annule"]

    def poser(valeur):
        choix[0] = valeur
        dlg.accept()
    ok = boutons.addButton(tr("Autoriser"), QDialogButtonBox.AcceptRole)
    sans = boutons.addButton(tr("Continuer sans"), QDialogButtonBox.ActionRole)
    ann = boutons.addButton(tr("Annuler"), QDialogButtonBox.RejectRole)
    ok.clicked.connect(lambda: poser("autorise"))
    sans.clicked.connect(lambda: poser("refuse"))
    ann.clicked.connect(dlg.reject)
    lay.addWidget(boutons)
    dlg.exec()
    return choix[0], retenir.isChecked() and choix[0] != "annule"


class DialogueExport(QDialog):
    """Options de l'export : journal de la session, mesure de performances, aperçu."""

    def __init__(self, parent, journal_disponible: bool):
        super().__init__(parent)
        self.setWindowTitle(tr("Exporter un diagnostic"))
        self.setMinimumWidth(520)
        lay = QVBoxLayout(self)
        intro = QLabel(tr("YACM écrit une archive (.zip) à l'endroit que vous choisirez : un rapport lisible, le même en JSON, et si vous le souhaitez la fin du journal. "
                          "Votre nom d'utilisateur, votre dossier personnel et le nom de la machine en sont retirés. Rien n'est envoyé : c'est à vous de la joindre à votre message."))
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.case_journal = QCheckBox(tr("Inclure la fin du journal de cette session"))
        self.case_journal.setEnabled(journal_disponible)
        self.case_journal.setChecked(journal_disponible)
        self.case_journal.setToolTip(tr("Disponible quand YACM a été lancé en mode debug.") if not journal_disponible else
                                     tr("Les dernières lignes du journal, avec les mêmes retraits que le rapport."))
        lay.addWidget(self.case_journal)
        self.case_mesure = QCheckBox(tr("Mesurer les performances (environ 10 secondes)"))
        self.case_mesure.setChecked(True)
        self.case_mesure.setToolTip(tr("Dessine la carte affichée plusieurs fois et chronomètre le rendu et l'affichage : utile pour comparer deux machines."))
        lay.addWidget(self.case_mesure)
        note = QLabel(tr("Hors mode « diagnostic », les indicateurs continus (images par seconde, ralentissements) ne sont pas dans le rapport."))
        note.setWordWrap(True)
        lay.addWidget(note)
        self.apercu = QPlainTextEdit()
        self.apercu.setReadOnly(True)
        self.apercu.setMinimumHeight(180)
        self.apercu.hide()
        lay.addWidget(self.apercu)
        self.boutons = QDialogButtonBox()
        self.bouton_apercu = self.boutons.addButton(tr("Aperçu du rapport"), QDialogButtonBox.ActionRole)
        self.bouton_export = self.boutons.addButton(tr("Exporter…"), QDialogButtonBox.AcceptRole)
        self.boutons.addButton(tr("Annuler"), QDialogButtonBox.RejectRole)
        self.boutons.accepted.connect(self.accept)
        self.boutons.rejected.connect(self.reject)
        lay.addWidget(self.boutons)

    def montrer_apercu(self, texte: str) -> None:
        self.apercu.setPlainText(texte)
        self.apercu.show()
