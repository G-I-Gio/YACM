"""Aperçu et barre d'aides à l'édition (grille, aimantation, repères, zone de sécurité) ; réglages mémorisés par utilisateur."""
from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget
from yacm_engine import impression
from ..apercu_aimant import BarreAide, ReglagesAide
from ..apercu_pivot import PreviewPivot

CLE_CONFIG = "aide_edition"
PX_PAR_MM_DEFAUT = 15.0


class AideEditionMixin:
    """Crée l'aperçu avec sa barre d'aides ; la barre et l'aperçu partagent les mêmes réglages."""

    def _px_par_mm(self) -> float:
        """Pixels de carte par millimètre : format de la carte (px) sur sa taille imprimée (mm) ; valeur neutre si le pack ne la donne pas."""
        try:
            W, H = self.data.format_of(self.card.get("type"))
            mm = impression.parametres(self.data.pack, (W, H))["taille_mm"][0]
            return W / mm if mm > 0 else PX_PAR_MM_DEFAUT
        except (AttributeError, KeyError, TypeError, ValueError, ZeroDivisionError):
            return PX_PAR_MM_DEFAUT

    def _creer_apercu(self) -> PreviewPivot:
        self.aide_edition = ReglagesAide.depuis(self.data.config().get(CLE_CONFIG))
        apercu = PreviewPivot(self.aide_edition, self._px_par_mm)
        self.barre_aide = BarreAide(self.aide_edition, self._px_par_mm)
        self.barre_aide.changed.connect(self._aide_edition_changee)
        apercu.multiChanged.connect(self._multi_change)
        self._zone_apercu = QWidget()
        v = QVBoxLayout(self._zone_apercu)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(self.barre_aide)
        v.addWidget(apercu, 1)
        return apercu

    def _aide_edition_changee(self) -> None:
        self.data.set_config(CLE_CONFIG, self.aide_edition.dict())
        self.preview.update()
