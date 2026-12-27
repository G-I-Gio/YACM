"""YACM — Yet Another Card Maker.  Lancement :  python APP.py
   Mode console :  python APP.py --render carte.yacmcard sortie.png [--x2]
   Mode debug   :  python APP.py --debug[=erreurs|normal|detail|tout|diagnostic]   (console + USERDATA/debug.log)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _langue_choisie(ws, args) -> str:
    """Première utilisation (aucune langue enregistrée) : la boîte de choix de langue ; son résultat est enregistré et la question n'est plus posée."""
    if "langue" not in ws.config() and "--no-selector" not in args:
        from yacm_app.dialogs import LangueDialog
        choix = LangueDialog(ws.lang_dirs())
        choix.exec()
        ws.set_config("langue", choix.code)
    return ws.config().get("langue", "fr")


def _activer_debug(args: list[str]) -> None:
    """`--debug[=niveau]` : journal et niveaux de trace, avant toute création de la QApplication."""
    dbg = next((a for a in args if a == "--debug" or a.startswith("--debug=")), None)
    if dbg:
        from yacm_app import debug
        from yacm_app.workspace import ROOT
        import os
        debug.enable(Path(os.environ.get("YACM_USERDATA") or (ROOT / "USERDATA")) / "debug.log", dbg.partition("=")[2] or "normal")


def main():
    args = sys.argv[1:]
    _activer_debug(args)
    if args[:1] == ["--render"]:
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QGuiApplication
        from yacm_app.workspace import Workspace
        from yacm_engine import render_card
        app = QGuiApplication([])
        ws = Workspace()
        card = ws.load_card(Path(args[1]))
        render_card(card, ws.pack, scale=2.0 if "--x2" in args else 1.0).save(args[2], "PNG")
        print("OK ->", args[2])
        return 0

    from PySide6.QtWidgets import QApplication
    from yacm_app.ui import MainWindow, apply_theme
    from yacm_app.workspace import Workspace
    from yacm_engine import i18n
    from yacm_app import diagnostic

    from yacm_app import icone
    icone.declarer_application_windows()                  # avant la première fenêtre : barre des tâches Windows
    app = QApplication(sys.argv)
    app.setApplicationName("YACM")
    app.setWindowIcon(icone.icone_application())
    ws = Workspace()
    code = _langue_choisie(ws, args)
    i18n.setup(ws.lang_dirs(), code)
    app._qt_tr = i18n.install_qt(app, code)
    apply_theme(app, ws.user / ".cache" / "ui")
    diagnostic.demarrer(app, ws)                         # machine et écrans dans le journal de debug ; en mode diagnostic : consentement puis rapport
    from yacm_app.dialogs import PackDialog
    cfg = ws.config()
    if not (cfg.get("pack_auto") and ws.pack is not None and cfg.get("pack") == ws.pack.id) and "--no-selector" not in args:
        dlg = PackDialog(ws, None, au_demarrage=True)
        if dlg.exec() and dlg.chosen:
            ws.open_pack(dlg.chosen)
        elif ws.pack is None:
            return 0
    if ws.pack is None:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.critical(None, "YACM", "Aucun pack disponible (dossier PACKS vide).")
        return 1
    win = MainWindow(ws)
    win.show()
    if ws.errors:
        win._flash("⚠  " + " · ".join(ws.errors), warn=True)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
