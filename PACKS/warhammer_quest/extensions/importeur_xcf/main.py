"""Importeur XCF — extension du pack Warhammer Quest : crée des cartes à partir de fichiers GIMP (.xcf)."""
from __future__ import annotations

from PySide6.QtWidgets import QInputDialog
from yacm_engine.i18n import tr


def _assurer_deck(ctx) -> bool:
    """Un deck doit être ouvert : on propose d'en créer un (temporaire tant qu'il n'est pas enregistré)."""
    fen, ws = ctx.fenetre, ctx.ws
    if ws.project is not None:
        return True
    nom, ok = QInputDialog.getText(fen, tr("Nouveau deck"), tr("Nom du deck :"), text="Import XCF")
    if not ok or not nom.strip():
        return False
    if not (fen.maybe_save() and fen._leave_session()):
        return False
    ws.start_new_deck_session(nom.strip())
    fen._load_into_ui(ws.new_card((fen.card.get("style_origine") or {}).get("id")), None)
    fen.refresh_gallery()
    return ws.project is not None


def importer(ctx):
    from xcf_fenetre import FenetreImport
    if not _assurer_deck(ctx):
        return
    dlg = FenetreImport(ctx)
    dlg.exec()
    if dlg.crees:
        ctx.fenetre.refresh_gallery()
        ctx.fenetre._flash(tr("{n} carte(s) importée(s) depuis GIMP", n=len(dlg.crees)))
