"""Styles : l'ordre des calques et les verrous font partie du « Placement » (appliquer / réappliquer / enregistrer)."""
import copy, os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import ordre, styles as sty

ws = Workspace(user=Path(tempfile.mkdtemp()))
pk = ws.pack
sid = next(s for s, x in pk.styles.items() if x.get("variante") and x.get("type") == "tresor")
ALL = {"fond", "couleurs", "polices", "tailles", "placement", "textes"}

def fresh():
    c = ws.new_card(sid)
    return c, pk.types[c["type"]]

c, t = fresh()
assert "ordre" not in c and sty.placement_diff(pk, c) == []
toks = [k for k in ordre.default_sequence(pk, c, t)]
a, b = "titre", "haut"
assert ordre.move(pk, c, t, a, -1, toks) and c["ordre"]
c["verrous"]["titre"] = False
assert sorted(sty.placement_diff(pk, c)) == ["@ordre", "@verrous"]
assert set(ws.style_diff(c)["placement"]) >= {"@ordre", "@verrous"}
assert ws.path_label(c["type"], "@ordre") and ws.path_label(c["type"], "@verrous")

# Placement coché : l'ordre et les verrous reviennent au style, même sans « Tout réinitialiser »
k = copy.deepcopy(c)
ws.apply_style(k, sid, ALL, False)
assert "ordre" not in k and k["verrous"]["titre"] is True and sty.placement_diff(pk, k) == []
k = copy.deepcopy(c)
ws.apply_style(k, sid, {"couleurs", "fond"}, False)                      # Placement décoché : rien ne bouge
assert k.get("ordre") == c["ordre"] and k["verrous"]["titre"] is False
# tout réinitialiser (Réappliquer) : retour à l'ordre et aux verrous d'origine
r = copy.deepcopy(c)
ws.apply_style(r, sid, {"placement"}, True)
assert "ordre" not in r and r["verrous"]["titre"] is True and sty.placement_diff(pk, r) == []
# catégorie Placement décochée : rien ne bouge
q = copy.deepcopy(c)
ws.apply_style(q, sid, {"couleurs"}, True)
assert q.get("ordre") == c["ordre"] and q["verrous"]["titre"] is False

# les objets : jamais touchés par « Appliquer »; supprimés seulement par « réinitialiser » sans les conserver
c["objets"] = [ws.make_text_object(c)]
c["objets"][0]["id"] = "o7"
ordre.move(pk, c, t, "obj:o7", -1, ordre.sequence(pk, c, t)[0])
x = copy.deepcopy(c); ws.apply_style(x, sid, ALL, False)
assert len(x["objets"]) == 1
x = copy.deepcopy(c); ws.apply_style(x, sid, ALL, True, True)
assert len(x["objets"]) == 1 and "ordre" not in x or "obj:o7" in x["ordre"]
assert ordre.current_nodes(pk, x, t) == ordre.base_nodes(pk, x, t)
x = copy.deepcopy(c); ws.apply_style(x, sid, ALL, True, False)
assert x["objets"] == [] and "ordre" not in x
# conserver les objets : leur place relative suit le calque qui les précédait
y = copy.deepcopy(c); y.pop("ordre"); y["objets"][0]["dessus"] = True
ordre.set_nodes_order(pk, y, t, list(reversed(ordre.current_nodes(pk, y, t))))
seq = ordre.sequence(pk, y, t)[0]
prev = ordre.default_sequence(pk, y, t)
assert seq.index("obj:o7") == len(seq) - 1 or seq[seq.index("obj:o7") - 1] in ordre.current_nodes(pk, y, t)

# style qui porte son ordre et ses verrous : appliqué sur une carte non modifiée
st = copy.deepcopy(pk.styles[sid]); st["id"] = "t_ordre"
base = ordre.base_nodes(pk, c, t)
st["ordre_calques"] = list(reversed(base)); st["verrous"] = {"fond": False}
pk.styles["t_ordre"] = st
z, _ = fresh()
ws.apply_style(z, "t_ordre", {"placement"}, False)
assert ordre.current_nodes(pk, z, t) == list(reversed(base)) and z["verrous"]["fond"] is False
assert sty.placement_diff(pk, z) == []                                    # le style d'origine est maintenant t_ordre
n = sty.new_card(pk, "t_ordre")
assert ordre.current_nodes(pk, n, t) == list(reversed(base)) and n["verrous"]["fond"] is False

# enregistrer comme style : ordre et verrous partent avec, objets exclus
c["verrous"]["fond"] = False
out = sty.save_style(pk, c, "Mon style", "mon_style")
assert out["ordre_calques"] == ordre.current_nodes(pk, c, t) and out["verrous"]["fond"] is False
assert all(not k.startswith("obj:") for k in out["ordre_calques"])
c2, _ = fresh(); out2 = sty.save_style(pk, c2, "Neutre", "neutre")
assert "ordre_calques" not in out2 and "verrous" not in out2

# changement de type : la carte reprend l'ordre du style de destination
e, _ = fresh()
e["verrous"]["titre"] = False
ws.convert_card(e, "evenement_donjon", ALL, True)
assert e["type"] == "evenement" and e["verrous"]["titre"] is True
print("OK")
