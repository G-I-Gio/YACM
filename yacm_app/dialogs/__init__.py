"""Boîtes de dialogue de l'application, une famille par fichier ; ce paquet les rassemble pour que `from .dialogs import XDialog` reste valable."""
from .apercus import SamplePreview, GridPreview
from .appliquer_style import ApplyStyleDialog
from .bibliotheque_styles import LibraryDialog, choisir_images
from .conflit_palettes import ConflitDegradeDialog
from .degrade import StopBar, GradientDialog
from .element_dialog import ElementDialog
from .export import ExportDialog
from .langue import LangueDialog
from .fichier_pack import PackDialog, SaveOptionsDialog, CorbeilleDialog
from .palettes_dialog import PalettesDialog
from .profil_pdf import ConflitProfilDialog
from .profils_pdf_dialog import ProfilsPdfDialog
from .profil_pdf import ChoisirProfilDialog, EnregistrerProfilDialog
from .projets import ProjectsDialog, CodeWarningDialog
from .series import SerieDialog, SeriePorteeDialog
from .table_dialog import TableDialog, BibliothequeDialog
from .types_perso_dialog import TypesPersoDialog, VersionsDialog

__all__ = [
    "SamplePreview",
    "GridPreview",
    "ApplyStyleDialog",
    "LibraryDialog",
    "choisir_images",
    "StopBar",
    "ConflitDegradeDialog",
    "GradientDialog",
    "ElementDialog",
    "ExportDialog",
    "LangueDialog",
    "PackDialog",
    "SaveOptionsDialog",
    "CorbeilleDialog",
    "PalettesDialog",
    "ChoisirProfilDialog",
    "EnregistrerProfilDialog",
    "ProjectsDialog",
    "CodeWarningDialog",
    "SerieDialog",
    "SeriePorteeDialog",
    "TableDialog",
    "BibliothequeDialog",
    "TypesPersoDialog",
    "ProfilsPdfDialog",
    "ConflitProfilDialog",
    "VersionsDialog",
]
