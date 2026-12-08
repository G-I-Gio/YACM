"""Enregistrer sous un nom déjà pris : on propose de remplacer (une de mes entrées) ou de changer de nom, jamais de créer un doublon en silence."""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from yacm_engine import recherche_palette as rech
from yacm_engine.i18n import tr


def enregistrer(parent, data, nom: str, appel) -> tuple[bool, object]:
    """Appelle `appel(nom, remplacer)` et, si le nom est déjà pris (`NomPrisError`), interroge l'utilisateur. Renvoie (fait, résultat) ; `fait` est faux quand
    l'utilisateur renonce ou veut choisir un autre nom (la fenêtre appelante reste alors ouverte). Un nom pris par une entrée du pack ou du fichier ne se remplace pas :
    on propose « … (perso) »."""
    remplacer = False
    while True:
        try:
            return True, appel(nom, remplacer)
        except rech.NomPrisError as err:
            existante = data.degrades.get(err.existant) or {}
            if err.verrouille:
                perso = rech.nom_libre(data.degrades, nom, tr("{n} (perso)"), tr("{n} (perso {k})"))
                box = QMessageBox(QMessageBox.Question, tr("Nom déjà utilisé"), tr("« {n} » est déjà le nom d'un dégradé du pack ou du fichier : il ne peut pas être remplacé.", n=nom), parent=parent)
                b_perso = box.addButton(tr("Enregistrer sous « {n} »", n=perso), QMessageBox.AcceptRole)
                box.addButton(tr("Choisir un autre nom"), QMessageBox.RejectRole)
                box.exec()
                if box.clickedButton() is not b_perso:
                    return False, None
                nom = perso
            else:
                box = QMessageBox(QMessageBox.Question, tr("Nom déjà utilisé"), tr("Un de vos dégradés s'appelle déjà « {n} ».", n=existante.get("nom", nom)), parent=parent)
                box.setInformativeText(tr("Remplacer l'ancien : les cartes qui l'utilisent suivent le nouveau."))
                b_remp = box.addButton(tr("Remplacer"), QMessageBox.AcceptRole)
                box.addButton(tr("Choisir un autre nom"), QMessageBox.RejectRole)
                box.exec()
                if box.clickedButton() is not b_remp:
                    return False, None
                remplacer = True
