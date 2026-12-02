"""API stable pour les scripts de modules (render.py / ui.py) : `from wqcards.api import *`.

Les primitives de dessin viennent du moteur de rendu ; en cas de changement interne, seul ce fichier suit.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath

from .i18n import N_, tr
from .modules import API_VERSION, fill, get_path, set_path
from .render import (Report, _draw_object as draw_object, _item as item, _obj_size as obj_size, advance, build_mask,
                     draw_coin, draw_fit_text, draw_placed, draw_run, draw_underline, fit_block, layout_flow, make_font,
                     paint_of, parse_markup)

__all__ = ["QPointF", "QRectF", "Qt", "QColor", "QImage", "QPainter", "QPainterPath", "N_", "tr", "API_VERSION", "fill",
           "get_path", "set_path", "Report", "draw_object", "item", "obj_size", "advance", "build_mask", "draw_coin",
           "draw_fit_text", "draw_placed", "draw_run", "draw_underline", "fit_block", "layout_flow", "make_font", "paint_of",
           "parse_markup"]
