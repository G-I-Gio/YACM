"""Le jambage du « J » de DONJON doit tenir dans la zone du titre (et du texte du bas) une fois la correction active."""
import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from yacm_engine import Pack, draw  # noqa: E402
from yacm_engine.styles import new_card  # noqa: E402
from yacm_engine import render_card  # noqa: E402

pack = Pack(ROOT / "PACKS" / "warhammer_quest")
for tid_style in ("tresor_classique", "evenement_donjon"):
    c = new_card(pack, tid_style)
    c["valeurs"]["titre.texte"] = "DONJON"
    c["valeurs"]["bas.texte"] = "Utilisation Donjon"
    for flag in (False, True):
        draw.COUNT_DESCENDERS = flag
        img, rep = render_card(c, pack, with_report=True)
        res = {}
        for key in ("titre", "bas"):
            z = c["valeurs"][f"{key}.zone"]
            it = next(i for i in rep.items if i["key"] == key)
            res[key] = (rep.sizes[key], z)
        print(tid_style, "jambages comptés" if flag else "V3.6", {k: v[0] for k, v in res.items()})
    # avec la correction, l'encre du titre ne dépasse pas la zone
    draw.COUNT_DESCENDERS = True
    for key in ("titre", "bas"):
        z = c["valeurs"][f"{key}.zone"]
        lines = [c["valeurs"][f"{key}.texte"]]
        from PySide6.QtCore import QRectF
        size, items, cap, ok = draw.fit_block(lines, "Garamond", False, False, QRectF(*z), 200, 10, 0.68, (6, 6))
        bottom = max(p.boundingRect().bottom() for p, _ in items)
        assert bottom <= z[1] + z[3] + 0.5, (key, bottom, z)
print("OK")
