"""Dédoublonnage des noms de choix : jamais de boucle infinie, même si le nom « suffixé » est déjà pris (a, a_3, a)."""
import os, signal, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from PySide6.QtGui import QImage, QColor
from yacm_engine import recettes as rc, types_perso as tp
from yacm_engine.pack import Pack

signal.signal(signal.SIGALRM, lambda *a: (_ for _ in ()).throw(AssertionError("boucle infinie")))
signal.alarm(30)
tmp = Path(tempfile.mkdtemp())
(tmp / "images").mkdir()
fs = []
for n in "abc":
    im = QImage(10, 10, QImage.Format_ARGB32); im.fill(QColor("red")); f = tmp / f"{n}.png"; im.save(str(f)); fs.append(str(f))

# 1) images : noms choisis a, a_3, a
out = {}
rc._preparer_images({"cle": "options", "sortie": "options_image"},
                    [{"fichier": fs[0], "nom": "a"}, {"fichier": fs[1], "nom": "a_3"}, {"fichier": fs[2], "nom": "a"}], tmp, "x", out)
vals = [o["valeur"] for o in out["options"]]
assert len(set(vals)) == 3 and vals[:2] == ["a", "a_3"], vals

# 2) liste de textes : libellés a_3, a, a
u = Path(tempfile.mkdtemp())
pk = Pack(ROOT / "PACKS" / "warhammer_quest", user=u)
nid = tp.dupliquer(pk, "equipement", "Boucle", "boucle")
iid = tp.ajouter_element(pk, nid, "texte_predefini", {"nom": "Rang", "options": "x\ny"})
tp.regler_element(pk, nid, iid, choix_liste=[{"libelle": "a_3", "texte": "1"}, {"libelle": "a", "texte": "2"}, {"libelle": "a", "texte": "3"}])
vals = [o["valeur"] for o in tp.lire_element(pk, nid, iid)["choix"]["options"]]
assert len(vals) == 3 and len(set(vals)) == 3, vals
signal.alarm(0)
print("OK dédoublonnage")
