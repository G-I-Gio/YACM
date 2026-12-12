"""Bouton ↺ des réglages de style : remet la valeur du style (ou du type) d'origine ; un réglage jamais modifié ne change rien ; pas de bouton sur les cases d'état."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.valeur_origine import reinitialiser
from yacm_app.workspace import Workspace
from yacm_engine.styles import type_of_style

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
nid = ws.dupliquer_type("equipement", "Essai origine")
iid = ws.ajouter_element(nid, "rectangle", {"nom": "Bande"})
sid = next(i for i, s in ws.pack.styles.items() if type_of_style(ws.pack, s) == nid)
w = ui.MainWindow(ws)
w.show()
w.dirty = False
w.action_new(sid)
styles = [f for f in w.panels.fws if getattr(f, "kind", "") == "style"]
styles = [f for f in styles if f.ctx.spec.get("cle")]
assert styles and all(hasattr(f, "bouton_origine") for f in styles if f.widget.layout() is not None and f.ctx.spec.get("widget") not in ("case_actif", "case_image"))
assert not any(hasattr(f, "bouton_origine") for f in styles if f.ctx.spec.get("widget") in ("case_actif", "case_image"))

rayon = next(f for f in styles if f.ctx.id == iid and f.ctx.spec.get("cle") == "rayon")
cle = f"{iid}.rayon"
assert not reinitialiser(w, rayon)                                    # rien n'a changé : rien à faire
assert not rayon.bouton_origine.isEnabled()                          # ↺ grisé tant que rien n'a changé
rayon.spin.setValue(40.0)
assert w.card["valeurs"][cle] == 40.0
assert rayon.bouton_origine.isEnabled()                              # actif dès qu'une valeur diffère
rayon.bouton_origine.click()                                          # retour à la valeur du type
assert cle not in w.card["valeurs"]
rayon = next(f for f in w.panels.fws if f.ctx.id == iid and f.ctx.spec.get("cle") == "rayon")
assert rayon.spin.value() == 0.0
assert not rayon.bouton_origine.isEnabled()                          # et de nouveau grisé après le retour

peinture = next(f for f in w.panels.fws if f.ctx.id == iid and f.ctx.spec.get("cle") == "peinture")
avant = dict(w.card["valeurs"][f"{iid}.peinture"])
nouvelle = {"type": "couleur", "couleur": "#12ab34"}
peinture.btn.changed.emit(nouvelle)
assert w.card["valeurs"][f"{iid}.peinture"] == nouvelle
peinture.bouton_origine.click()                                       # valeur du style d'origine
assert w.card["valeurs"][f"{iid}.peinture"] == avant, w.card["valeurs"][f"{iid}.peinture"]

# éditeur de type : après « enregistrer », la valeur d'origine est celle qui vient d'être enregistrée
w.dirty = False
w.action_editeur_demarrer() if hasattr(w, "action_editeur_demarrer") and not getattr(w, "editeur", None) else None
if getattr(w, "editeur", None):
    rayon = next(f for f in w.panels.fws if f.ctx.id == iid and f.ctx.spec.get("cle") == "rayon")
    rayon.spin.setValue(25.0)
    assert w._enregistrer_modele()
    rayon = next(f for f in w.panels.fws if f.ctx.id == iid and f.ctx.spec.get("cle") == "rayon")
    rayon.spin.setValue(60.0)
    rayon.bouton_origine.click()
    rayon = next(f for f in w.panels.fws if f.ctx.id == iid and f.ctx.spec.get("cle") == "rayon")
    assert rayon.spin.value() == 25.0, rayon.spin.value()
else:
    raise SystemExit("éditeur de type non démarré dans le test")
print("OK ui_valeur_origine")
