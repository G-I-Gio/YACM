"""Ctrl+B / Ctrl+I / Ctrl+U dans l'éditeur de texte riche : les raccourcis agissent sur la sélection."""
import os, sys
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
app = QApplication.instance() or QApplication([])
from yacm_app.widgets import RichEdit

r = RichEdit(False, False, 90)
r.show()
for touche, balise in ((Qt.Key_B, "b"), (Qt.Key_I, "i"), (Qt.Key_U, "u")):
    r.set_markup("abc")
    r.edit.setFocus()
    r.edit.selectAll()
    QTest.keyClick(r.edit, touche, Qt.ControlModifier)
    app.processEvents()
    m = r.markup()
    assert m == (f"<{balise}>abc</{balise}>" if balise != "u" else m) and m != "abc", f"Ctrl+{chr(touche)} sans effet : {m!r}"
    QTest.keyClick(r.edit, touche, Qt.ControlModifier)
    assert r.markup() == "abc", "second appui : retour à l'état d'origine"
print("OK ui_raccourcis_texte")
