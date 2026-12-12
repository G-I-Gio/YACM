"""Flèches ▲/▼ du panneau Calques : ordre réel de dessin, pour les objets ET les calques du modèle."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("tresor_classique")
w.card["objets"] = [ws.make_image_object(w.card, "x.png"), ws.make_text_object(w.card)]
w.card["objets"][1]["id"] = "o2"
w.refresh_layers()
keys = lambda: [w.layers.item(i).data(ui.Qt.UserRole) for i in range(w.layers.count())]        # du dessus vers le dessous
n0 = keys()
assert n0[0] == "obj:o2" and n0[-1] == "fond" and "obj:o1" in n0, n0                      # texte dessus en haut, image dessous en bas
assert len(n0) > 3 and w.b_reset_ordre.isHidden()
assert "ordre" not in w.card

# verrouillé = ni déplacé ni réordonné : les calques du modèle sont verrouillés par défaut
w.select("obj:o2")                                    # objet libre non verrouillé en haut
w.select("bordures"); k0 = keys()
w.move_selected(+1); w.move_selected(-1)
assert keys() == k0 and "ordre" not in w.card
assert w.lbl_sel.text() and w.chk_lock.isEnabled() and w.sec_props.isEnabled()      # calque sans position : verrou accessible
assert not w.sp_x.isEnabled()
# un calque verrouillé ne se déplace pas lui-même, mais ne bloque pas les autres : on le dépasse d'un cran, comme n'importe quel voisin
for k in n0:
    if not k.startswith("obj:"):
        w.card["verrous"][k] = False
w.card["verrous"]["pastille"] = True
w.refresh_layers()
w.select("pastille"); kp = keys(); w.move_selected(+1)
assert keys() == kp and "ordre" not in w.card                     # le calque verrouillé reste où il est
w.select("obj:o1")
for _ in range(len(n0)):
    avant = keys(); i0 = avant.index("obj:o1")
    w.move_selected(+1)
    apres = keys()
    if i0 > 0:                                                    # un seul cran : on échange avec le voisin immédiat, verrouillé ou non
        assert apres.index("obj:o1") == i0 - 1 and apres[i0] == avant[i0 - 1], (avant, apres)
assert keys()[0] == "obj:o1", keys()
w.move_selected(-1)                                               # et on redescend d'un cran, y compris sous un calque verrouillé
assert keys().index("obj:o1") == 1
w.reset_layer_order()
w.card["verrous"]["pastille"] = False; w.refresh_layers()

# un objet traverse les calques du modèle un par un, comme n'importe quel autre
w.select("obj:o1")
for step in range(1, len(n0)):
    i0 = keys().index("obj:o1")
    w.move_selected(+1)
    k = keys()
    assert k.index("obj:o1") == i0 - 1 or i0 == 0, (step, k)
assert keys()[0] == "obj:o1", keys()
w.move_selected(+1)                                                      # déjà tout en haut : sans effet
assert keys()[0] == "obj:o1"
assert w.card.get("ordre") and not w.b_reset_ordre.isHidden()

# un calque du modèle se déplace aussi (sans changer les autres)
mid = [k for k in keys() if not k.startswith("obj:")]
cal = mid[1]
w.select(cal)
before = keys()
w.move_selected(-1)
after = keys()
assert after.index(cal) == before.index(cal) + 1 and after.index(mid[2]) == before.index(mid[2]) - 1, (before, after)
assert w.b_up.isEnabled() and w.b_down.isEnabled()

# le rendu suit l'ordre; la valeur du calcul (rapport, valeurs) ne change pas
img_custom = w.data.render(w.card) if hasattr(w.data, "render") else None

# rétablir l'ordre du style
w.reset_layer_order()
assert "ordre" not in w.card and keys() == n0, keys()
assert w.b_reset_ordre.isHidden()
# monter puis descendre un calque listé ramène la liste au même ordre
w.select("obj:o1"); k0 = keys(); w.move_selected(+1); w.move_selected(-1); assert keys() == k0, (k0, keys())
# bout de liste : sans effet (le fond est lui-même un calque)
w.reset_layer_order()
w.select("obj:o1"); k0 = keys()
for _ in range(len(k0) + 2):
    w.move_selected(-1)
assert keys()[-1] == "obj:o1", keys()      # au bout de la liste, sous le fond
w.reset_layer_order()
print("OK")
