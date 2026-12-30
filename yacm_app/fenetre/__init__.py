"""Morceaux de la fenêtre principale, un mixin par responsabilité (voir yacm_app/ui.py)."""
from __future__ import annotations

from .historique import HistoriqueMixin
from .construction import ConstructionMixin
from .panneaux import PanneauxMixin
from .etat import EtatMixin
from .calques import CalquesMixin
from .alignement import AlignementMixin
from .liaisons import LiaisonsMixin
from .arc import ArcMixin
from .aide_edition import AideEditionMixin
from .objets import ObjetsMixin
from .rendu import RenduMixin
from .galerie import GalerieMixin
from .sessions_ui import SessionsUiMixin
from .projets_ui import ProjetsUiMixin
from .fichiers_ui import FichiersUiMixin
from .diagnostic_ui import DiagnosticMixin
from .packs_ui import PacksUiMixin
from .editeur_type import EditeurTypeMixin
from .series_ui import SeriesUiMixin
from .import_ui import ImportUiMixin
from .extensions_menu import ExtensionsMenuMixin

__all__ = [
    "HistoriqueMixin",
    "ConstructionMixin",
    "PanneauxMixin",
    "EtatMixin",
    "CalquesMixin",
    "AlignementMixin",
    "LiaisonsMixin",
    "ArcMixin",
    "AideEditionMixin",
    "ObjetsMixin",
    "RenduMixin",
    "GalerieMixin",
    "SessionsUiMixin",
    "ProjetsUiMixin",
    "FichiersUiMixin",
    "DiagnosticMixin",
    "PacksUiMixin",
    "EditeurTypeMixin",
    "SeriesUiMixin",
    "ImportUiMixin",
    "ExtensionsMenuMixin",
]
