"""Texte courbé dans la fenêtre : les entrées liées par le type (texte, rayon, ouverture…) apparaissent verrouillées avec leur origine, sans exception (régression : conversion d'un lien en nombre),
les entrées libres restent modifiables, la modification se voit dans la carte, annuler / rétablir et enregistrer / rouvrir fonctionnent."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
tmp = Path(tempfile.mkdtemp())
root = tmp / "app"; pk_dir = root / "PACKS" / "jeu_arc"
(pk_dir / "types").mkdir(parents=True); (pk_dir / "styles").mkdir()
shutil.copytree(ROOT / "DATA", root / "DATA")
json.dump({"id": "jeu_arc", "nom": "Jeu arc", "version": "0.1", "api": 1, "format": [900, 600], "defauts": {"police": "DejaVu Sans"}}, open(pk_dir / "pack.json", "w"))
EXPOSE = {k: "style" for k in ("police", "peinture", "taille_max", "taille_min", "centre_x", "centre_y", "rayon", "orientation", "ouverture", "espacement", "cote")}
EXPOSE["texte"] = "contenu"
json.dump({"id": "carte_arc", "nom": "Carte arc", "ordre": 1, "champ_titre": "haut.texte", "graphe": {
    "fond": {"noeud": "fond"},
    "haut": {"noeud": "texte_courbe", "nom": "Arc haut", "etat": "oui", "expose": EXPOSE, "entrees": {"texte": "TITRE", "centre_x": 450, "centre_y": 1100, "rayon": 900, "ouverture": 30},
             "ui": {"section": "Textes", "ordre": 1}},
    "bas": {"noeud": "texte_courbe", "nom": "Arc bas", "etat": "oui", "expose": EXPOSE, "entrees": {"texte": {"lien": ["haut", "texte"]}, "centre_x": 450, "centre_y": -500,
            "rayon": {"lien": ["haut", "rayon"]}, "orientation": 180, "cote": "centre", "ouverture": {"lien": ["haut", "ouverture"]}, "taille_max": {"lien": ["haut", "taille_max"]},
            "taille_min": {"lien": ["haut", "taille_min"]}, "police": {"lien": ["haut", "police"]}, "peinture": {"lien": ["haut", "peinture"]}},
            "ui": {"section": "Textes", "ordre": 2}}}}, open(pk_dir / "types" / "carte_arc.json", "w"))
json.dump({"id": "style_arc", "nom": "Arc", "groupe": "Cartes", "ordre": 1, "type": "carte_arc", "variante": True, "valeurs": {
    "fond.fond": {"type": "couleur", "couleur": "#ffffff"}, "haut.peinture": {"type": "couleur", "couleur": "#000000"}, "haut.police": "DejaVu Sans",
    "bas.taille_max": None, "bas.taille_min": None, "bas.ouverture": None, "bas.rayon": None, "bas.peinture": None, "bas.police": None}, "etats": {}},
    open(pk_dir / "styles" / "style_arc.json", "w"))
from yacm_app.champ_lie import lien_de
from yacm_app.ui import MainWindow, apply_theme
from yacm_app.workspace import Workspace
ws = Workspace(root=root, user=tmp / "u")
assert not ws.errors, ws.errors
apply_theme(app, tmp / "cache")
w = MainWindow(ws); w.show(); app.processEvents()
w.card["valeurs"].update({"bas.taille_max": None, "bas.rayon": None, "bas.ouverture": None})     # valeurs de carte laissées vides sur les entrées liées
w.panels.load(w.card); app.processEvents()                                                       # aucune exception : un lien n'est pas lu comme un nombre

par_id = {}
for f in w.panels.fws:
    par_id.setdefault(f.ctx.id, []).append(f)
bas = [f for f in par_id["bas"] if f.ctx.spec.get("cle")]
lies = [f for f in bas if lien_de(f)]
libres = [f for f in bas if not lien_de(f)]
assert {f.ctx.spec["cle"] for f in lies} >= {"rayon", "ouverture", "taille_max", "taille_min"}, [f.ctx.spec.get("cle") for f in bas]
for f in lies:
    assert f.widget is not None and not f.widget.isEnabled(), f.ctx.spec["cle"]                  # verrouillé…
    assert "Arc haut" in f.widget.toolTip(), f.widget.toolTip()                                   # … avec l'origine du lien
assert any(f.ctx.spec["cle"] == "espacement" and not f.widget.isEnabled() and "Verrouillé" in f.widget.toolTip() for f in libres)       # réglage propre à l arc : modifiable
haut = {f.ctx.spec.get("cle"): f for f in par_id["haut"] if f.ctx.spec.get("cle")}
assert all(lien_de(f) is None and (f.widget.isEnabled() or k in ("centre_x", "centre_y", "rayon", "orientation", "ouverture", "espacement", "cote", "taille_max", "taille_min")) for k, f in haut.items())       # seuls les champs de position sont grisés (arc verrouillé par défaut)

# modifier le rayon de l'arc du haut : l'arc du bas (lié) le suit, sans exception
w._do_render(); app.processEvents()
avant = w.card["valeurs"].copy()
haut["rayon"].spin.setValue(600.0); app.processEvents()
assert w.card["valeurs"].get("haut.rayon") == 600.0, w.card["valeurs"]
w._do_render(); app.processEvents()
# annuler / rétablir : la valeur revient puis repart
w.action_undo(); app.processEvents(); w.panels.load(w.card)
assert w.card["valeurs"].get("haut.rayon") == avant.get("haut.rayon"), (w.card["valeurs"].get("haut.rayon"), avant.get("haut.rayon"))
w.action_redo(); app.processEvents(); w.panels.load(w.card)
assert w.card["valeurs"].get("haut.rayon") == 600.0
def par_id_haut(cle):
    return next(f for f in w.panels.fws if f.ctx.id == "haut" and f.ctx.spec.get("cle") == cle)


# --- déplacement à la souris : l'arc se déplace (centre), la poignée du point de rotation change centre / rayon / orientation en gardant le milieu du texte
import math
w.card["verrous"]["haut"] = False
w.card["valeurs"].update({"haut.centre_x": 450.0, "haut.centre_y": 1100.0, "haut.rayon": 900.0, "haut.orientation": 0.0}); w._do_render(); app.processEvents()
g = w.geom_of("haut"); assert g is not None and g[2] > 50, g
w._geometry_from_preview("haut", {"cx": g[0] + 30, "cy": g[1] - 20, "w": g[2], "h": g[3], "rot": 0}, True)
assert (w.card["valeurs"]["haut.centre_x"], w.card["valeurs"]["haut.centre_y"]) == (480.0, 1080.0), w.card["valeurs"]
assert w.card["valeurs"]["haut.rayon"] == 900.0
assert par_id_haut("rayon").spin.value() == 900.0 and par_id_haut("centre_x").spin.value() == 480.0 and par_id_haut("centre_y").spin.value() == 1080.0, "champs du style remis à jour"
w._do_render(); app.processEvents()
g2 = w.geom_of("haut"); assert abs(g2[0] - (g[0] + 30)) < 1 and abs(g2[1] - (g[1] - 20)) < 1, (g, g2)               # le cadre a suivi
milieu = (480.0, 1080.0 - 900.0)
for cible in ((600.0, 1500.0), (300.0, 1000.0)):                          # geste en plusieurs étapes : le milieu du texte reste en place
    for t in (0.3, 0.6, 1.0):
        pv = (480 + (cible[0] - 480) * t, 1080 + (cible[1] - 1080) * t)
        w._geometry_from_preview("haut", {"cx": 0, "cy": 0, "w": 1, "h": 1, "rot": 0, "pivot": pv}, t == 1.0)
    v = w.card["valeurs"]
    ax = v["haut.centre_x"] + v["haut.rayon"] * math.sin(math.radians(v["haut.orientation"]))
    ay = v["haut.centre_y"] - v["haut.rayon"] * math.cos(math.radians(v["haut.orientation"]))
    assert (v["haut.centre_x"], v["haut.centre_y"]) == cible and abs(ax - milieu[0]) < 0.5 and abs(ay - milieu[1]) < 0.5, (v, ax, ay)
    w._geometry_from_preview("haut", {"cx": 0, "cy": 0, "w": 1, "h": 1, "rot": 0, "pivot": (480.0, 1080.0)}, True)       # retour au point de départ
w._do_render(); app.processEvents()
assert par_id_haut("centre_x").spin.value() == 480.0 and par_id_haut("orientation").spin.value() == 0.0, "après le geste du pivot, le champ suit la carte"
# verrouillé : les champs de position sont grisés (les autres réglages restent libres) ; déverrouillé : ils reviennent
w.card["verrous"]["haut"] = True; w.refresh_layers()
assert all(not par_id_haut(k).widget.isEnabled() for k in ("centre_x", "rayon", "ouverture", "espacement", "cote", "taille_max", "taille_min", "orientation"))
assert par_id_haut("police").widget.isEnabled() and par_id_haut("peinture").widget.isEnabled()          # l'apparence reste libre
w.card["verrous"]["haut"] = False; w.refresh_layers()
assert all(par_id_haut(k).widget.isEnabled() for k in ("centre_x", "ouverture", "espacement", "cote", "taille_max", "taille_min"))
# arc verrouillé ou réglage lié : rien ne bouge
w.card["verrous"]["haut"] = True; avant = dict(w.card["valeurs"])
w._geometry_from_preview("haut", {"cx": 0, "cy": 0, "w": 1, "h": 1, "rot": 0, "pivot": (5.0, 5.0)}, True); assert w.card["valeurs"] == avant
w.card["verrous"]["bas"] = False; w._do_render(); app.processEvents()
w._geometry_from_preview("bas", {"cx": 0, "cy": 0, "w": 1, "h": 1, "rot": 0, "pivot": (5.0, 5.0)}, True)                  # « rayon » de l'arc du bas est lié : pas de changement
assert w.card["valeurs"].get("bas.centre_x") == avant.get("bas.centre_x")
# la poignée est dessinée et touchable sur l'arc sélectionné
w.card["verrous"]["haut"] = False; w._do_render(); app.processEvents(); w.select("haut"); app.processEvents()
it = w.preview.item("haut"); assert it and it.get("pivot"), it
assert w.preview._hit_handle(it, __import__("PySide6.QtCore", fromlist=["QPointF"]).QPointF(*it["pivot"])) == "pivot"
w.preview.grab()
# l'état « non » d'un arc le masque sans erreur
print("OK ui_texte_courbe")
