"""Tabulation dans les textes : retrait de paragraphe, saut de taquet en milieu de ligne, largeur en cadratins (pack › carte), éditeur."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import Qt, QEvent
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine.pack import Pack
from yacm_engine import styles as sty
from yacm_engine.graph import render_card

pk = Pack(ROOT / "PACKS" / "warhammer_quest")
assert not pk.errors, pk.errors


def rendu(vals):
    c = sty.new_card(pk, "evenement_simple"); c.setdefault("valeurs", {}).update({"flux.taille_max": 30, "flux.taille_min": 30, **vals})
    return render_card(c, pk)

# 1. la tabulation décale le texte : image différente d'un texte sans tab ; deux tabs plus loin qu'une
base = rendu({"flux.regles": "Abc def ghi"})
un = rendu({"flux.regles": "\tAbc def ghi"})
deux = rendu({"flux.regles": "\t\tAbc def ghi"})
assert base != un and un != deux
# 2. la largeur de la tabulation est réglable (cadratins) : 4 cadratins == deux tabs de 2
assert rendu({"flux.regles": "\tAbc def ghi", "flux.tabulation": 4.0}) == deux
# 3. tab seule en milieu de ligne = saut jusqu'au taquet (≠ une espace)
assert rendu({"flux.regles": "A\tB"}) != rendu({"flux.regles": "A B"})
# 4. valeur absurde : pas de plantage
for v in (0, -3, "x", None, 1e9):
    rendu({"flux.regles": "\tAbc", "flux.tabulation": v})
# 5. titre / bas : la tabulation devient une espace
assert rendu({"titre.texte": "A\tB"}) == rendu({"titre.texte": "A B"})

# 6. éditeur : Tab, Maj+Tab, Entrée garde le retrait, double Entrée l'arrête
from yacm_app.widgets import RichEdit
ed = RichEdit(False, False)
e = ed.edit


def touche(k, mods=Qt.NoModifier):
    e.keyPressEvent(QKeyEvent(QEvent.KeyPress, k, mods))

e.setPlainText("")
touche(Qt.Key_Tab); e.insertPlainText("a")
assert e.toPlainText() == "\ta"
touche(Qt.Key_Return); e.insertPlainText("b")
assert e.toPlainText() == "\ta\n\tb", repr(e.toPlainText())
touche(Qt.Key_Return); touche(Qt.Key_Return); e.insertPlainText("c")
assert e.toPlainText() == "\ta\n\tb\n\nc", repr(e.toPlainText())
e.setPlainText("\t\tx"); touche(Qt.Key_Backtab)
assert e.toPlainText() == "\tx"
assert "\t" in ed.markup()
ed.set_markup("\tdécalé"); assert e.toPlainText() == "\tdécalé"

# 7. à côté d'une image (zone étroite) le retrait est conservé
from PySide6.QtCore import QRectF
from yacm_engine.draw import ArtMask, layout_flow
m = ArtMask(768, 1152)
for y in range(200, 700):
    m.rows[y] = (380, 754)
T = "Texte assez long pour passer à la ligne plusieurs fois dans la zone étroite à gauche de l'image."
xs = []
for tab in ("", "\t", "\t\t"):
    r = layout_flow([{"paras": [[(tab + T, False, False, False)]], "px": 40, "gap": 0}], "Garamond", QRectF(14, 131, 740, 779), m, 8, 1.0, 340.0)
    xs.append(min(p.x for p in r.items))
assert xs[0] < xs[1] < xs[2], xs

# 8. bouton ¶ : tabulations / espaces visibles dans tous les éditeurs, sans toucher au texte ; l'état est communiqué pour être enregistré
from PySide6.QtGui import QTextOption
autre = RichEdit(True, False)
vus = []
RichEdit.sur_marques = vus.append
ed.btn_marques.click()
assert RichEdit._marques and autre.btn_marques.isChecked()
for x in (ed, autre):
    assert x.edit.document().defaultTextOption().flags() & QTextOption.ShowTabsAndSpaces
assert vus == [True] and ed.markup() == "\tdécalé"
ed.btn_marques.click()
assert not RichEdit._marques and not autre.edit.document().defaultTextOption().flags() & QTextOption.ShowTabsAndSpaces and vus == [True, False]
RichEdit.sur_marques = None
print("ok test_tabulation")
