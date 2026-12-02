"""Titres en gras / italique / souligné : cases définies par le pack, effet sur le rendu."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
from yacm_engine import render_card

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
for style in ("tresor_classique", "evenement_donjon", "monstre_parchemin", "piece_couloir", "pouvoir_parchemin", "bestiaire_parchemin"):
    w.action_new(style)
    w.dirty = False
    bars = [f for f in w.panels.fws if f.__class__.__name__ == "FormatTexte" and f.ctx.id == "titre"]
    assert len(bars) == 1 and set(bars[0].btns) == {"gras", "italique", "souligne", "sans_accents"}, (style, bars)
    assert bars[0].widget.isVisibleTo(w)
    cases = {k: type("B", (), {"widget": b})() for k, b in bars[0].btns.items()}
    base = render_card(w.card, ws.pack)
    seen = [base]
    for k in ("gras", "italique", "souligne"):
        cur = cases[k].widget.isChecked()
        assert w.card["valeurs"][f"titre.{k}"] is cur, (style, k)      # l'état initial vient du pack
        cases[k].widget.setChecked(not cur)
        app.processEvents()
        assert w.card["valeurs"][f"titre.{k}"] is (not cur), k
        img = render_card(w.card, ws.pack)
        assert all(img != o for o in seen), (style, k)
        seen.append(img)
        cases[k].widget.setChecked(cur)
    w.dirty = False
print("OK")
