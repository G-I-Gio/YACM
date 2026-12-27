"""Icône de YACM : fichiers présents et complets, ICO valide, QIcon chargée, appel Windows sans effet ailleurs."""
import os
import struct
import sys
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app import icone

for t in icone.TAILLES:
    f = icone.DOSSIER / "png" / f"yacm_{t}.png"
    assert f.is_file(), f
from PySide6.QtGui import QImage
for t in icone.TAILLES:
    img = QImage(str(icone.DOSSIER / "png" / f"yacm_{t}.png"))
    assert (img.width(), img.height()) == (t, t) and img.hasAlphaChannel() and img.pixelColor(0, 0).alpha() == 0, t
ico = (icone.DOSSIER / "yacm.ico").read_bytes()
n = struct.unpack("<H", ico[4:6])[0]
assert ico[:4] == b"\x00\x00\x01\x00" and n == len(icone.TAILLES)
assert [(ico[6 + 16 * i] or 256) for i in range(n)] == sorted(icone.TAILLES)
assert not icone.icone_application().isNull()
assert 256 in [s.width() for s in icone.icone_application().availableSizes()]
icone.declarer_application_windows()                       # ne doit rien lever, quel que soit le système
print("OK test_icone")
