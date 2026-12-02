"""La molette ne change jamais une liste déroulante, et ne change un champ numérique que s'il a été cliqué (focus) ; sinon le panneau défile."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QComboBox, QScrollArea, QVBoxLayout, QWidget, QSpinBox
app = QApplication.instance() or QApplication([])
from yacm_app.ui import apply_theme
apply_theme(app, Path(tempfile.mkdtemp()))

host = QWidget(); lay = QVBoxLayout(host)
cb = QComboBox(); cb.addItems(["a", "b", "c"]); cb.setCurrentIndex(1); lay.addWidget(cb)
sp = QSpinBox(); sp.setRange(0, 100); sp.setValue(50); lay.addWidget(sp)
sp2 = QSpinBox(); sp2.setRange(0, 100); sp2.setValue(50); lay.addWidget(sp2)
lay.addSpacing(2000)
sa = QScrollArea(); sa.setWidgetResizable(True); sa.setWidget(host); sa.resize(300, 300); sa.show(); app.processEvents()
assert sa.verticalScrollBar().maximum() > 0
pos = QPointF(cb.width() / 2, cb.height() / 2)
for _ in range(3):
    ev = QWheelEvent(pos, cb.mapToGlobal(pos), QPoint(0, 0), QPoint(0, -120), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    app.sendEvent(cb, ev)
assert cb.currentIndex() == 1, "la molette a changé la liste"
assert sa.verticalScrollBar().value() > 0, "le panneau n'a pas défilé"

def molette(w, d=-120):
    pos = QPointF(w.width() / 2, w.height() / 2)
    app.sendEvent(w, QWheelEvent(pos, w.mapToGlobal(pos), QPoint(0, 0), QPoint(0, d), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))


from PySide6.QtCore import QEvent
from PySide6.QtTest import QTest
sa.verticalScrollBar().setValue(0)
sa.activateWindow(); sp2.setFocus(Qt.TabFocusReason); app.processEvents()      # focus sans clic (Tab, activation de la fenêtre…)
for _ in range(3):
    molette(sp)                                      # champ non cliqué : la valeur ne bouge pas, le panneau défile
assert sp.value() == 50 and sa.verticalScrollBar().value() > 0, (sp.value(), sa.verticalScrollBar().value())
for _ in range(3):
    molette(sp.lineEdit())                           # la zone de saisie interne se comporte comme le champ
assert sp.value() == 50
molette(sp2, 120)                                    # focus venu du clavier, sans clic : la molette ne change rien
assert sp2.value() == 50, sp2.value()
sp2.clearFocus(); sp2.setFocus(Qt.MouseFocusReason); app.processEvents()          # focus « de souris » donné sans appui (la molette elle-même en donne) : pas armé
molette(sp2, 120)
assert sp2.value() == 50, sp2.value()


def clic(w):
    QTest.mouseClick(w.lineEdit() if hasattr(w, "lineEdit") else w, Qt.LeftButton)
    app.processEvents()


clic(sp2)                                            # vrai clic sur le champ : la molette change sa valeur
molette(sp2, 120)
assert sp2.value() == 51, sp2.value()
app.sendEvent(sp2, QEvent(QEvent.Leave))             # le curseur sort du champ : le focus reste (clavier) mais la molette ne change plus rien
assert sp2.hasFocus() or sp2.lineEdit().hasFocus()
molette(sp2, 120)
assert sp2.value() == 51, sp2.value()
clic(sp2)                                            # il faut recliquer pour réarmer
molette(sp2, 120)
assert sp2.value() == 52, sp2.value()
clic(sp)                                             # clic sur un autre champ : le premier n'est plus actif
molette(sp2, 120)
assert sp2.value() == 52, sp2.value()
molette(sp, 120)
assert sp.value() == 51, sp.value()
# la molette ne donne jamais le focus au champ survolé (politique WheelFocus remplacée)
assert sp.focusPolicy() != Qt.WheelFocus and cb.focusPolicy() != Qt.WheelFocus
clic(sp2); sa.verticalScrollBar().setValue(0)
for _ in range(2):
    molette(sp)
assert not (sp.hasFocus() or sp.lineEdit().hasFocus()), "la molette a donné le focus au champ survolé"
assert sp2.hasFocus() or sp2.lineEdit().hasFocus(), "le focus cliqué a été perdu"
print("ok molette")
