"""Éléments liés : déplacement en bloc (souris, flèches, alignement), Ctrl = seul, rotation synchronisée sans dérive, verrou commun, détacher, éléments du type (éditeur)."""
import os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
from yacm_engine import alignement as al

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
w.action_new("tresor_classique")
objs = []
for i, (x, y) in enumerate(((200.0, 300.0), (400.0, 300.0), (300.0, 600.0)), 1):
    o = ws.make_text_object(w.card)
    o.update(id=f"t{i}", x=x, y=y, l=100, h=60)
    objs.append(o)
w.card["objets"] = objs
w.commit(); w.refresh_layers()
g = lambda k: w.geom_of(k)
pos = lambda k: (round(g(k)[0], 1), round(g(k)[1], 1))
obj = lambda i: next(o for o in w.card["objets"] if o["id"] == i)

# -- sans liaison : rien ne change
assert w._appartenance() == {} and not w._a_des_liaisons()
w.select("obj:t1"); w.set_geom("obj:t1", 210, 300, 100, 60, 0)
assert pos("obj:t2") == (400.0, 300.0)

# -- créer une liaison : une liaison à un seul membre est inerte
w._liaison_ecrire("obj:t1", "nouveau")
lid = obj("t1")["liaison"]
assert w.card["liaisons"][lid]["rotation"] is False and w._appartenance() == {}
w.set_geom("obj:t1", 220, 300, 100, 60, 0)
assert pos("obj:t2") == (400.0, 300.0)
w.select("obj:t2"); w._liaison_ecrire("obj:t2", "o:" + lid)
assert set(w._appartenance()) == {"obj:t1", "obj:t2"} and w._membres("obj:t1") == ["obj:t1", "obj:t2"]
assert "obj:t3" not in w._appartenance()
assert "🔗" in w.layers.item([w.layers.item(i).data(ui.Qt.UserRole) for i in range(w.layers.count())].index("obj:t1")).text()
w.select("obj:t1")
assert w.preview.lies == ["obj:t2"] and "Liés" in w.lbl_liaison.text()

# -- déplacement en bloc : même décalage, l'élément libre ne bouge pas
w.set_geom("obj:t1", 250, 320, 100, 60, 0)
assert pos("obj:t1") == (250.0, 320.0) and pos("obj:t2") == (430.0, 320.0) and pos("obj:t3") == (300.0, 600.0)
# flèches du clavier
w._nudged(5, -4)
assert pos("obj:t1") == (255.0, 316.0) and pos("obj:t2") == (435.0, 316.0)
# champs X / Y
w.sp_x.setValue(round(255 - 50) + 20)
assert pos("obj:t1") == (275.0, 316.0) and pos("obj:t2") == (455.0, 316.0)
# alignement : le bloc entier suit (même décalage)
w.cb_align_ref.setCurrentIndex(0)
d1 = al.boite(*g("obj:t1")); d2 = al.boite(*g("obj:t2"))
w._aligner("gauche")
assert abs(al.boite(*g("obj:t1"))[0]) < 0.1
assert abs((al.boite(*g("obj:t2"))[0] - al.boite(*g("obj:t1"))[0]) - (d2[0] - d1[0])) < 0.1            # écart relatif conservé
assert pos("obj:t3") == (300.0, 600.0)

# -- glisser à la souris : le calcul repart de la position de départ (pas de dérive), un seul geste
w.set_geom("obj:t1", 200, 300, 100, 60, 0); w.set_geom("obj:t2", 400, 300, 100, 60, 0)      # remise à plat (cascade : t2 suit, puis on le replace)
w.set_geom("obj:t1", 200, 300, 100, 60, 0)
start1, start2 = g("obj:t1"), g("obj:t2")
for k in range(1, 8):
    w._geometry_from_preview("obj:t1", {"cx": start1[0] + 7.3 * k, "cy": start1[1] + 3.1 * k, "w": 100, "h": 60, "rot": 0}, False)
w._geometry_from_preview("obj:t1", {"cx": start1[0] + 51.1, "cy": start1[1] + 21.7, "w": 100, "h": 60, "rot": 0}, True)
assert abs(g("obj:t2")[0] - (start2[0] + 51.1)) < 0.11 and abs(g("obj:t2")[1] - (start2[1] + 21.7)) < 0.11, (g("obj:t2"), start2)
assert w._snap_liaison is None

# -- Ctrl + glisser : l'élément bouge seul
s1, s2 = g("obj:t1"), g("obj:t2")
w.preview.solo = True
w._geometry_from_preview("obj:t1", {"cx": s1[0] + 40, "cy": s1[1], "w": 100, "h": 60, "rot": 0}, True)
w.preview.solo = False
assert abs(g("obj:t1")[0] - (s1[0] + 40)) < 0.11 and g("obj:t2")[:2] == s2[:2] and not w._liaison_seule

# -- redimensionner : pas de cascade
s2 = g("obj:t2")
w.set_geom("obj:t1", g("obj:t1")[0] + 10, g("obj:t1")[1], 140, 60, 0)
assert g("obj:t2")[:2] == s2[:2]

# -- rotation : sans synchronisation, chacun la sienne ; avec, tout le bloc tourne autour de l'élément qu'on tourne
w.set_geom("obj:t1", 200, 300, 100, 60, 0); w.set_geom("obj:t1", 200, 300, 100, 60, 0)
w.set_geom("obj:t2", 400, 300, 100, 60, 0) if False else None
for k in ("t1", "t2"):
    obj(k)["rot"] = 0
obj("t1").update(x=200.0, y=300.0, l=100, h=60); obj("t2").update(x=400.0, y=300.0, l=100, h=60)
w.select("obj:t1")
w.set_geom("obj:t1", 200, 300, 100, 60, 30)
assert obj("t1")["rot"] == 30 and obj("t2")["rot"] == 0 and pos("obj:t2") == (400.0, 300.0)
w.set_geom("obj:t1", 200, 300, 100, 60, 0)
assert w.chk_liaison_rot.isEnabled()
w.chk_liaison_rot.setChecked(True)
assert w.card["liaisons"][lid]["rotation"] is True
w.set_geom("obj:t1", 200, 300, 100, 60, 90)
assert abs(g("obj:t2")[0] - 200) < 0.11 and abs(g("obj:t2")[1] - 500) < 0.11 and obj("t2")["rot"] == 90, (pos("obj:t2"), obj("t2")["rot"])
assert pos("obj:t3") == (300.0, 600.0)
w.set_geom("obj:t1", 200, 300, 100, 60, 0)                       # retour : les positions reviennent
assert abs(g("obj:t2")[0] - 400) < 0.11 and abs(g("obj:t2")[1] - 300) < 0.11 and obj("t2")["rot"] == 0
# rotation à la souris en plusieurs étapes : pas de dérive
s2 = g("obj:t2")
for k in range(1, 30):
    w._geometry_from_preview("obj:t1", {"cx": 200, "cy": 300, "w": 100, "h": 60, "rot": 7.7 * k % 180}, False)
w._geometry_from_preview("obj:t1", {"cx": 200, "cy": 300, "w": 100, "h": 60, "rot": 0}, True)
assert abs(g("obj:t2")[0] - s2[0]) < 0.11 and abs(g("obj:t2")[1] - s2[1]) < 0.11, (g("obj:t2"), s2)

# -- boutons de rotation 90° : la liaison tourne aussi
w.select("obj:t1"); w._rot_by(90)
assert obj("t1")["rot"] == 90 and obj("t2")["rot"] == 90 and abs(g("obj:t2")[1] - 500) < 0.11, (pos("obj:t2"), obj("t2")["rot"])
w._rot_by(-90)
assert obj("t2")["rot"] == 0 and abs(g("obj:t2")[0] - 400) < 0.11 and abs(g("obj:t2")[1] - 300) < 0.11

# -- verrou commun
w.select("obj:t1")
w.chk_lock.setChecked(True)
assert obj("t1")["verrou"] and obj("t2")["verrou"] and not obj("t3").get("verrou")
assert w.is_locked("obj:t2") and w.locks()["obj:t2"] and not w.is_locked("obj:t3")
assert not w.cb_liaison.isEnabled()                                      # une liaison verrouillée ne se modifie pas
assert all(not b.isEnabled() for b in w.b_align.values())
w.chk_lock.setChecked(False)
assert not obj("t1")["verrou"] and not obj("t2")["verrou"] and not w.is_locked("obj:t2")
# un verrou posé à la main sur un seul membre verrouille quand même tout le bloc
obj("t2")["verrou"] = True
assert w.is_locked("obj:t1") and w.locks()["obj:t1"]
obj("t2")["verrou"] = False

# -- détacher
w.select("obj:t2"); w.b_liaison_detacher.click()
assert "liaison" not in obj("t2") and w._appartenance() == {} and "liaisons" not in w.card
w.set_geom("obj:t1", 300, 300, 100, 60, 0)
assert pos("obj:t3") == (300.0, 600.0)
# l'historique rejoue les liaisons
w.action_undo()
assert obj("t2").get("liaison") == lid

# -- duplication : la copie n'est pas liée ; suppression d'un membre : le dernier restant est libéré
w._liaison_ecrire("obj:t3", "nouveau"); l3 = obj("t3")["liaison"]
w.select("obj:t1"); w._liaison_ecrire("obj:t1", "o:" + l3); w.select("obj:t3")
assert set(w._appartenance()) == {"obj:t1", "obj:t3"}
w.duplicate_selected()
copie = w.sel_obj()
assert "liaison" not in copie and copie["id"] not in [k[4:] for k in w._appartenance()]
w.select("obj:t3"); w.delete_selected()
assert "liaison" not in obj("t1") and "liaisons" not in w.card and w._appartenance() == {}

# -- noms, recherche et fenêtre « Gérer les liaisons »
from PySide6.QtWidgets import QInputDialog
from yacm_app.dialogs.liaisons_dialog import LiaisonsDialog
o3 = ws.make_text_object(w.card); o3.update(id="t3", x=300.0, y=600.0, l=100, h=60)
w.card["objets"].append(o3); w.commit(); w.refresh_layers()
w.select("obj:t1")
QInputDialog.getText = staticmethod(lambda *a, **k: ("Titre + image", True))
w._liaison_action("nouveau")
nom_l = obj("t1")["liaison"]
assert w.card["liaisons"][nom_l]["nom"] == "Titre + image"
w.select("obj:t2"); w._liaison_ecrire("obj:t2", "o:" + nom_l)
w.select("obj:t3"); QInputDialog.getText = staticmethod(lambda *a, **k: ("Autre", True)); w._liaison_action("nouveau")
cb = w.cb_liaison
assert [cb.itemText(i) for i in range(cb.count())] == ["Aucune", "Titre + image", "Autre"], [cb.itemText(i) for i in range(cb.count())]
cb.showPopup()
pop = cb._popup
ec = (cb.screen() or app.primaryScreen()).availableGeometry()
cb.hidePopup()
w.move(ec.right() - 120, ec.bottom() - 60); cb.showPopup(); pop = cb._popup           # fenêtre collée au coin de l'écran : le menu reste visible
assert pop.x() + pop.width() <= ec.right() + 4 and pop.y() + pop.height() <= ec.bottom() + 4 and pop.x() >= ec.left() and pop.y() >= ec.top()
cb.hidePopup(); w.move(ec.left() + 50, ec.top() + 50); cb.showPopup(); pop = cb._popup
pop.recherche.setText("titre")
vis = [pop.liste.item(i).text() for i in range(pop.liste.count()) if not pop.liste.item(i).isHidden()]
assert vis == ["Titre + image"], vis
pop.recherche.setText("zzz"); assert not pop.vide.isHidden() or pop.vide.isVisibleTo(pop)
pop.recherche.setText("autre")
pop._choisir(pop.liste.currentItem()); cb.hidePopup()
assert obj("t3")["liaison"] != nom_l and w.cb_liaison.currentText() == "Autre"
w.select("obj:t3"); w._liaison_ecrire("obj:t3", "o:" + nom_l)
fiches = w.liaisons_fiches()
f = next(x for x in fiches if x["id"] == "o:" + nom_l)
assert f["nom"] == "Titre + image" and [k for k, _ in f["membres"]] == ["obj:t1", "obj:t2", "obj:t3"] and f["modifiable"] and [k for k, _ in f["candidats"]] == ["obj:o1"]
dlg = LiaisonsDialog(w)
assert dlg.liste.count() >= 1
dlg.liste.setCurrentRow([x["id"] for x in dlg._fiches].index("o:" + nom_l))
assert dlg.ed_nom.text() == "Titre + image" and dlg.membres.count() == 3 and dlg.lbl_id.text() == nom_l
dlg.ed_nom.setText("Bloc A"); dlg._renommer()
assert w.card["liaisons"][nom_l]["nom"] == "Bloc A"
dlg.membres.setCurrentRow(2); dlg._retirer()
assert "liaison" not in obj("t3") and dlg.membres.count() == 2
dlg.cb_ajout.setCurrentIndex(dlg.cb_ajout.findData("obj:t3")); dlg._ajouter()
assert obj("t3")["liaison"] == nom_l and dlg.membres.count() == 3
dlg.membres.setCurrentRow(0); dlg._retirer(); dlg.membres.setCurrentRow(0); dlg._retirer()      # il n'en reste qu'un : la liaison disparaît
assert nom_l not in (w.card.get("liaisons") or {}) and w._appartenance() == {}
dlg.close()
w.action_undo(); w.action_undo()
for k in ("t1", "t2", "t3"):
    obj(k).pop("liaison", None)
w.card.pop("liaisons", None)

# -- éléments du type (moteur) : lecture, ordre des calques inchangé, suppression d'un membre
nid = ws.dupliquer_type("equipement", "Essai liaisons")
a = ws.ajouter_element(nid, "texte_libre", {"nom": "Aaa"})
b = ws.ajouter_element(nid, "texte_libre", {"nom": "Bbb"})
c = ws.ajouter_element(nid, "texte_libre", {"nom": "Ccc"})
l1 = ws.regler_liaison(nid, a, "nouveau", "Titre + sous-titre")
assert l1 and ws.types[nid]["liaisons"][l1] == {"nom": "Titre + sous-titre", "rotation": False}
assert ws.types[nid]["graphe"][a]["liaison"] == l1
assert ws.regler_liaison(nid, b, l1) == l1
assert ws.calques(nid)[a]["liaison"] == l1 and ws.calques(nid)[c]["liaison"] is None
for mauvais in ("inconnue",):
    try:
        ws.regler_liaison(nid, c, mauvais); raise AssertionError("liaison inconnue acceptée")
    except ValueError:
        pass
try:
    ws.regler_liaison(nid, "zzz", l1); raise AssertionError("élément inconnu accepté")
except ValueError:
    pass
ws.regler_options_liaison(nid, l1, rotation=True)
assert ws.types[nid]["liaisons"][l1]["rotation"] is True
# sur une carte du type : déplacer a déplace b (positions de la variante affichée)
from yacm_engine.styles import type_of_style
sid = next(i for i, st in ws.pack.styles.items() if type_of_style(ws.pack, st) == nid)
w.dirty = False
w.action_new(sid)
assert w.card["type"] == nid and set(w._appartenance()) == {a, b}
ga, gb, gc = g(a), g(b), g(c)
w.card["verrous"].update({a: False, b: False, c: False})
w.set_geom(a, ga[0] + 20, ga[1] + 10, ga[2], ga[3], 0)
assert abs(g(b)[0] - (gb[0] + 20)) <= 1 and abs(g(b)[1] - (gb[1] + 10)) <= 1 and g(c)[:2] == gc[:2], (g(b), gb)
# verrou commun aussi pour le type
w.card["verrous"][a] = True
assert w.is_locked(b) and not w.is_locked(c)
w.card["verrous"][a] = False
# dans une carte (hors éditeur), les liaisons du type ne se règlent pas
w.select(a)
assert not w.cb_liaison.isEnabled() and "éditeur de type" in w.lbl_liaison.text() or "Liés" in w.lbl_liaison.text()
# supprimer un membre dissout la liaison (il n'en resterait qu'un)
ws.supprimer_bloc(nid, b)
assert "liaisons" not in ws.types[nid] and "liaison" not in ws.types[nid]["graphe"][a]
print("OK ui_liaisons")
