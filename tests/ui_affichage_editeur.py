"""Ce que l'utilisateur VOIT dans le mode édition du type : on agit sur de vrais boutons et on relit les widgets affichés (pas seulement les données)."""
import os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QPushButton, QToolButton
app = QApplication.instance() or QApplication([])
from yacm_app.ui import MainWindow, apply_theme
from yacm_app.workspace import Workspace
from yacm_engine import types_perso as tp

tmp = Path(tempfile.mkdtemp())
try:
    ws = Workspace(user=tmp)
    apply_theme(app, tmp / "cache")
    w = MainWindow(ws)
    w.show()
    nid = ws.dupliquer_type("tresor", "Mon trésor")
    ws.ajouter_element(nid, "champ_sans_affichage", {"nom": "Clé"})
    w.action_new(ws.variants_of(nid)[0])
    app.processEvents()

    # --- menu : une seule entrée d'édition, dont le texte suit l'état
    assert w.act_ed_toggle.text() == "Passer en mode édition du type de carte" and w.act_ed_toggle.isEnabled()
    assert not [a for a in vars(w) if a.startswith("act_ed_") and a != "act_ed_toggle"], "plus d'autres entrées « Éditeur de type : … »"
    assert w.bandeau.isHidden()
    w.act_ed_toggle.trigger()
    app.processEvents()
    assert not w.bandeau.isHidden() and w.act_ed_toggle.text() == "Quitter le mode édition du type de carte"

    # --- liste des éléments : noms affichés = ordre de la liste de l'espace de travail, sans élément de service ni objets libres
    def affiches():
        return [b.text() for b in w.findChildren(QPushButton) if b.toolTip().startswith("Sélectionner")]
    attendu = [lib for _, lib in ws.blocs_du_type(nid)]
    assert affiches() == attendu and len(attendu) >= 5
    assert not any("objets_dessus" in t or "objets_dessous" in t or "_sel" in t for t in affiches())
    for sym in ("▲", "▼", "⚙", "🗑"):
        assert len([b for b in w.findChildren(QToolButton) if b.text() == sym]) == len(attendu), sym

    # --- un clic réel sur ▼ de la première ligne : la liste AFFICHÉE change, et les champs de Contenu suivent le même ordre
    avant = affiches()
    descendre = [b for b in w.findChildren(QToolButton) if b.text() == "▼"]
    descendre[0].click()
    app.processEvents()
    apres = affiches()
    assert apres[0] == avant[1] and apres[1] == avant[0] and apres[2:] == avant[2:], (avant, apres)
    ids = [i for i, _ in ws.blocs_du_type(nid)]
    vus = []
    for f in w.panels.fws:
        if f.kind == "champ" and f.ctx.id in ids and f.ctx.id not in vus:
            vus.append(f.ctx.id)
    assert vus == [i for i in ids if i in vus], ("champs de Contenu dans l'ordre de la liste", vus, ids)
    # monter la ligne remise en tête restaure l'ordre
    [b for b in w.findChildren(QToolButton) if b.text() == "▲"][1].click()
    app.processEvents()
    assert affiches() == avant

    # --- ordre des champs d'un élément : ce que règle l'engrenage est ce qui s'affiche
    cible = next(i for i in ids if len([c for c in tp.lire_element(ws.pack, nid, i)["ordre_champs"]]) >= 2) if any(
        len(tp.lire_element(ws.pack, nid, i)["ordre_champs"]) >= 2 for i in ids) else None
    assert cible, "au moins un élément a deux champs de Contenu"
    if cible:
        cles = tp.lire_element(ws.pack, nid, cible)["ordre_champs"]
        ws.regler_element(nid, cible, ordre_champs=list(reversed(cles)))
        w._recharger_modele()
        app.processEvents()
        vus = [f.ctx.spec["cle"] for f in w.panels.fws if f.kind == "champ" and f.ctx.id == cible and f.ctx.spec["cle"] in cles]
        assert vus == list(reversed(cles)), (vus, cles)

    # --- quitter : plus de bandeau, plus de liste d'éléments, le texte de la bascule revient
    w.act_ed_toggle.trigger()
    app.processEvents()
    assert w.bandeau.isHidden() and w.act_ed_toggle.text() == "Passer en mode édition du type de carte"
    assert not [b for b in w.findChildren(QPushButton) if b.toolTip().startswith("Sélectionner")]
    print("OK ui_affichage_editeur")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
