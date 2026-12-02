"""Warhammer Quest 1995 — Éditeur de cartes.  Lancement :  python APP.py
   Mode console :  python APP.py --render DATA/CARTES/ma_carte.wqcard sortie.png [--x2]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "app"))


def main():
    args = sys.argv[1:]
    if args[:1] == ["--render"]:
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QGuiApplication
        from wqcards.core import Data
        from wqcards.render import render_card
        app = QGuiApplication([])
        data = Data()
        card = data.load_card(Path(args[1]))
        render_card(card, data, scale=2.0 if "--x2" in args else 1.0).save(args[2], "PNG")
        print("OK ->", args[2])
        return 0

    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication
    from wqcards.core import Data
    from wqcards.ui import MainWindow, apply_theme

    app = QApplication(sys.argv)
    app.setApplicationName("WQ Card Maker")
    from wqcards import i18n
    data = Data()
    code = data.config().get("langue", "fr")
    i18n.setup([data.root / "LANG", data.user / "LANG"], code)
    app._qt_tr = i18n.install_qt(app, code)
    apply_theme(app, data.user / ".cache" / "ui")
    win = MainWindow(data)
    win.show()
    if data.errors:
        win._flash("⚠  " + " · ".join(data.errors), warn=True)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
