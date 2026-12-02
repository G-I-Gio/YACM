"""Option « Sans accents » d'un champ texte : le rendu retire les accents, la saisie les garde."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import render_card
from yacm_engine.draw import sans_accents

assert sans_accents("ÉPÉE DE BANNISSEMENT") == "EPEE DE BANNISSEMENT"
assert sans_accents("Çà et là, où Noël ÏÖÜ œuf ŒUVRE Æsir æ") == "Ca et la, ou Noel IOU oeuf OEUVRE AEsir ae"
assert sans_accents("A-B 12 ?!") == "A-B 12 ?!" and sans_accents("") == ""

ws = Workspace(user=Path(tempfile.mkdtemp()))
def rendu(c):
    return render_card(c, ws.pack)
def egal(a: QImage, b: QImage) -> bool:
    return a.size() == b.size() and a.constBits().tobytes() == b.constBits().tobytes()

testes = 0
for style, champs in (("tresor_donjon", ("haut", "titre", "bas")), ("evenement_donjon", ("haut", "titre", "bas")), ("monstre_parchemin", ("titre",))):
    try:
        c0 = ws.new_card(style)
    except Exception:
        continue
    for ch in champs:
        if f"{ch}.texte" not in c0["valeurs"] and ch != "titre":
            continue
        c = ws.new_card(style)
        accentue, plat = "ÉPÉE ÇA ŒUF", "EPEE CA OEUF"
        c["valeurs"][f"{ch}.texte"] = accentue
        c["etats"][ch] = True if ch != "titre" else c["etats"].get(ch, True)
        if ch == "haut":
            c["etats"]["haut"] = True
        sans = rendu(c)
        assert ws.val(c, f"{ch}.sans_accents", False) is False
        a_accents = rendu(c)
        assert egal(sans, a_accents)                                     # décoché : rien ne change
        c["valeurs"][f"{ch}.sans_accents"] = True
        coche = rendu(c)
        c2 = ws.new_card(style); c2["valeurs"][f"{ch}.texte"] = plat
        c2["etats"] = dict(c["etats"])
        assert egal(coche, rendu(c2)), (style, ch)                       # coché : identique au même texte sans accents
        assert not egal(coche, a_accents), (style, ch)                   # et différent du rendu accentué
        assert c["valeurs"][f"{ch}.texte"] == accentue                   # la saisie garde ses accents
        c["valeurs"][f"{ch}.sans_accents"] = False
        assert egal(rendu(c), a_accents)                                 # décocher ramène les accents
        testes += 1
assert testes >= 5, testes
print("test_sans_accents OK", testes)
