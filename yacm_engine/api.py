"""API stable pour les scripts de nœuds (rendu.py) : `from yacm_engine.api import *`.

Les primitives de dessin viennent de draw.py ; en cas de changement interne, seul ce fichier suit.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen

from .draw import (POLICE_REPLI, SANS_FALLBACK, Report, advance, balanced_split, build_mask, clamp_px, draw_fit_text, draw_object, draw_placed,
                   draw_run, draw_underline, families, fit_block, item, layout_flow, make_font, obj_size, paint_of,
                   parse_markup, strip_markup)
from .i18n import N_, tr
from .formes import dessiner_rect
from .teinte_image import dessiner_image
from .texte_riche import dessiner_mots
from .nodes import NODE_API

__all__ = ["QPointF", "QRectF", "Qt", "QBrush", "QPen", "QColor", "QFont", "QFontMetricsF", "QImage", "QPainter", "QPainterPath", "N_", "tr",
           "NODE_API", "dessiner_image", "dessiner_mots", "dessiner_rect", "POLICE_REPLI", "SANS_FALLBACK", "Report", "advance", "balanced_split", "build_mask", "clamp_px", "draw_fit_text",
           "draw_object", "draw_placed", "draw_run", "draw_underline", "families", "fit_block", "item", "layout_flow",
           "make_font", "obj_size", "paint_of", "parse_markup", "strip_markup"]
