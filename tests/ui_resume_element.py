"""Éditeur de type : sous chaque élément, une ligne de résumé (nombre de choix, « Autre » autorisé, table, définitif, optionnel) qui suit les réglages."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QLabel
app = QApplication.instance() or QApplication([])
from yacm_app.ligne_element import texte_resume
from yacm_app.ui import MainWindow, apply_theme
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
try:
    ws = Workspace(user=tmp)
    apply_theme(app, tmp / "cache")
    w = MainWindow(ws)
    nid = ws.dupliquer_type("equipement", "Résumé")
    sid = ws.variants_of(nid)[0]
    liste = ws.ajouter_element(nid, "texte_predefini", {"nom": "Rang", "options": "Un\nDeux\nTrois", "autre": "Autre…"})
    fixe = ws.ajouter_element(nid, "texte_fixe", {"nom": "Mention", "texte": "x"})

    r = ws.resume_element(nid, liste)
    assert r["genre"] == "texte" and r["n"] == 3 and r["autre"] and r["table"] is None and r["fixe"] == [] and r["etat"] is None, r
    assert texte_resume(r) == "3 texte(s) · « Autre » autorisé", texte_resume(r)
    f = ws.resume_element(nid, fixe)
    assert f["fixe"] == ["contenu"] and not f["tout_fixe"], f
    assert texte_resume(f) == "définitif : texte", texte_resume(f)

    # réglages : tout définitif, optionnel / absent, « Autre » retiré
    info = ws.lire_element(nid, liste)
    ws.regler_element(nid, liste, fixe=list(info["categories"]), etat="non", texte_libre="")
    r = ws.resume_element(nid, liste)
    assert r["tout_fixe"] and r["etat"] == "non" and not r["autre"], r
    assert texte_resume(r) == "3 texte(s) · définitif · absent", texte_resume(r)

    # affichage dans la liste des éléments de l'éditeur
    w.action_new(sid)
    w.action_editeur_demarrer()
    app.processEvents()
    textes = [l.text() for l in w.findChildren(QLabel)]
    assert "3 texte(s) · définitif · absent" in textes, [t for t in textes if "texte(s)" in t]
    ws.regler_element(nid, liste, fixe=[], etat="oui", texte_libre="Autre…")
    w._recharger_modele()
    app.processEvents()
    textes = [l.text() for l in w.findChildren(QLabel)]
    assert "3 texte(s) · « Autre » autorisé" in textes, [t for t in textes if "texte(s)" in t]
    w.dirty = False
    print("OK ui_resume_element")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
