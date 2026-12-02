"""Ctrl+B / Ctrl+I / Ctrl+U dans une zone de texte : traités directement sur la zone, sans dépendre des raccourcis de la fenêtre."""
import weakref

from PySide6.QtCore import QEvent, QObject, Qt

_TOUCHES = {Qt.Key_B: "b", Qt.Key_I: "i", Qt.Key_U: "u"}


class TouchesFormat(QObject):
    def __init__(self, zone, basculer):
        super().__init__(zone)
        self._zone, self._basculer = zone, weakref.WeakMethod(basculer)   # pas de référence forte : la zone et son éditeur restent libérables
        zone.installEventFilter(self)

    def eventFilter(self, obj, ev):
        if obj is self._zone and ev.type() in (QEvent.ShortcutOverride, QEvent.KeyPress):
            quoi = _TOUCHES.get(ev.key())
            if quoi and ev.modifiers() == Qt.ControlModifier:
                if ev.type() == QEvent.KeyPress:
                    if self._basculer():
                        self._basculer()(quoi)
                ev.accept()
                return True
        return False
