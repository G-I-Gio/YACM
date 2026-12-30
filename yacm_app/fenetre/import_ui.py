"""Import de cartes dans le deck ouvert : Fichier → « Importer une carte / un deck… » et clic droit dans la galerie."""
from __future__ import annotations

import logging
from PySide6.QtWidgets import QFileDialog, QMessageBox
from yacm_engine.i18n import tr
from ..erreurs import afficher_erreur
from ..workspace import CARD_EXTS, DECK_EXTS

_log = logging.getLogger("yacm")


class ImportUiMixin:
    """Ajoute à la suite du deck les cartes de fichiers .yacmcard / .yacmdeck, sans les ouvrir."""

    def action_importer_cartes(self, *_) -> None:
        """Choix des fichiers (plusieurs possibles), puis ajout à la fin du deck ; sans deck ouvert, on propose d'en créer un."""
        if getattr(self, "editeur", None):
            QMessageBox.information(self, tr("Importer"), tr("Terminez d'abord la modification du type de carte."))
            return
        if self.data.project is None and not self._ensure_project():
            return
        filtre = tr("Carte ou deck") + " (" + " ".join("*" + e for e in CARD_EXTS + DECK_EXTS) + ")"
        fichiers, _ = QFileDialog.getOpenFileNames(self, tr("Importer une carte / un deck dans ce deck"), str(self.data.user / "PROJETS"), filtre)
        if not fichiers:
            return
        try:
            bilan = self.data.importer_cartes(fichiers)
        except (ValueError, OSError) as exc:
            _log.exception("import de cartes impossible")
            afficher_erreur(self, tr("Import impossible"), exc)
            return
        self._thumbs.clear()
        self.refresh_gallery()
        self.refresh_history()
        self._update_count()
        self._flash(tr("{n} carte(s) importée(s) à la suite du deck", n=bilan["cartes"]))
        notes = self._notes_import(bilan)
        if notes:
            QMessageBox.warning(self, tr("Import de cartes"), "\n\n".join(notes))

    @staticmethod
    def _notes_import(bilan: dict) -> list[str]:
        """Ce qu'il faut dire après un import : fichiers refusés, images copiées sous un autre nom, ressources locales conservées."""
        notes = []
        if bilan["erreurs"]:
            notes.append(tr("{n} carte(s) importée(s). Non importé :", n=bilan["cartes"]) + "\n" + "\n".join(bilan["erreurs"][:15]))
        if bilan["renommees"]:
            notes.append(tr("{n} image(s) du fichier portaient le nom d'une de vos images avec un autre contenu : elles sont copiées sous un autre nom (vos images n'ont pas changé).", n=len(bilan["renommees"])))
        if bilan["conservees"]:
            notes.append(tr("{n} ressource(s) (police, dégradé…) existaient déjà avec un autre contenu : vos versions sont conservées.", n=len(bilan["conservees"])))
        return notes
