"""Pack de preuve : le nombre de symboles est celui du rang (2 à 10), un grand symbole pour A, J, Q, K ; symbole de coin en bas à droite, au-dessus du rang."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine.pack import Pack
from yacm_engine.styles import new_card
from yacm_engine.graph import render_card

pk = Pack(ROOT / "exemples" / "cartes_classiques")
assert not pk.errors, pk.errors

def blobs(img, x0, y0, x1, y1):
    """Nombre de taches d'encre (pixels non fond) dans le rectangle, par remplissage de proche en proche sur une grille de 4 px."""
    pts = {(x, y) for y in range(y0, y1, 4) for x in range(x0, x1, 4) if sum(img.pixelColor(x, y).getRgb()[:3]) < 600}
    n = 0
    while pts:
        n += 1; pile = [pts.pop()]
        while pile:
            x, y = pile.pop()
            for d in ((4, 0), (-4, 0), (0, 4), (0, -4)):
                if (x + d[0], y + d[1]) in pts:
                    pts.discard((x + d[0], y + d[1])); pile.append((x + d[0], y + d[1]))
    return n

def carte(rang, couleur="coeur"):
    c = new_card(pk, "classique"); c["valeurs"]["rang.texte"] = rang; c["valeurs"]["couleur.choix"] = couleur
    return render_card(c, pk)

for rang in "2 3 4 5 6 7 8 9 10".split():
    assert blobs(carte(rang), 150, 180, 600, 880) == int(rang), rang      # zone centrale : hors rangs et symboles de coin
for rang in "A J Q K".split():
    assert blobs(carte(rang), 150, 180, 600, 880) == 1, rang

# symbole de coin du bas : mêmes couleurs, juste au-dessus du rang du bas (pas de symbole tourné)
img = carte("5", "coeur")
assert blobs(img, 625, 825, 725, 918) == 1 and blobs(img, 620, 925, 735, 1035) >= 1
assert blobs(img, 25, 135, 125, 225) == 1, "symbole de coin du haut conservé"
print("ok symboles")
