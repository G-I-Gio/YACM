"""Boîtes de dialogue de l'application, une famille par fichier ; ce paquet les rassemble pour que `from .dialogs import XDialog` reste valable."""
from .apercus import SamplePreview, GridPreview
from .appliquer_style import ApplyStyleDialog
from .bibliotheque_styles import LibraryDialog
from .degrade import StopBar, GradientDialog
from .element_dialog import ElementDialog
from .export import ExportDialog
from .langue import LangueDialog
from .fichier_pack import PackDialog, SaveOptionsDialog, CorbeilleDialog
from .projets import ProjectsDialog, CodeWarningDialog
from .series import SerieDialog, SeriePorteeDialog
from .table_dialog import TableDialog, BibliothequeDialog
from .types_perso_dialog import TypesPersoDialog, VersionsDialog

__all__ = [
    "SamplePreview",
    "GridPreview",
    "ApplyStyleDialog",
    "LibraryDialog",
    "StopBar",
    "GradientDialog",
    "ElementDialog",
    "ExportDialog",
    "LangueDialog",
    "PackDialog",
    "SaveOptionsDialog",
    "CorbeilleDialog",
    "ProjectsDialog",
    "CodeWarningDialog",
    "SerieDialog",
    "SeriePorteeDialog",
    "TableDialog",
    "BibliothequeDialog",
    "TypesPersoDialog",
    "VersionsDialog",
]
