"""Non-régression sur un vrai deck allégé (exemples/installation/deck_reel_allege.yacmdeck : 8 cartes de production, images réduites, polices embarquées).
Même contrôle que le test d'installation (tools/verifier_installation.py, comparaison avec Qt seul) : chaque carte est rendue puis comparée à une image
de référence réduite (exemples/installation/ref_deck_reel/NN.png). Mise à jour volontaire après un changement de rendu voulu :
python tools/verifier_installation.py --maj-refs  (puis relire les images)."""
import os, sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
app = QApplication.instance() or QApplication([])
import verifier_installation as vi
from yacm_engine.draw import families

if "Arial Black" not in families():                  # les références ont été rendues avec Arial Black (pastilles d'or)
    print("IGNORÉ : police Arial Black absente de cette machine"); raise SystemExit(77)          # 77 = ignoré (voir tests/run_all.py)

n = 0
for i, (nom, img, avert) in enumerate(vi.rendre_deck()):
    assert not avert, (nom, avert)
    assert (img.width(), img.height()) == (780, 1230), nom
    ref = QImage(str(vi.REFS / f"{i:02d}.png"))
    assert not ref.isNull(), f"référence absente : {i:02d}.png (lancer tools/verifier_installation.py --maj-refs)"
    moy, forts = vi.ecart(vi.reduire(img), ref)
    assert moy <= vi.STRICT_MOYEN and forts <= vi.STRICT_FORTS, f"{nom} : écart moyen {moy:.2f}, pixels très différents {forts:.3%}"
    n += 1
assert n == 8, n
print("OK")
