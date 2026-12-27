"""Types hérités, variantes et portées des styles (pack / type / variante)."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from yacm_app.workspace import Workspace  # noqa: E402
from yacm_engine.check import check_pack  # noqa: E402
from yacm_engine import render_card  # noqa: E402

ws = Workspace(user=tempfile.mkdtemp())
p = ws.pack
assert list(p.types) == ["tresor", "equipement", "evenement", "monstre", "bestiaire", "passage_niveau", "piece", "pouvoir", "dos_simple", "dos_sort", "dos_valeur", "dos_tresor"] and p.abstraits == {"standard", "fiche"}
assert p.types["tresor"]["graphe"].keys() == p.types["equipement"]["graphe"].keys()
assert check_pack(p) == [], check_pack(p)
assert ws.variants_of("tresor") == ["tresor_classique", "tresor_donjon", "tresor_objectif"]
assert ws.variants_of("equipement") == ["equipement_base", "equipement_achete"]

# carte neuve : variante mémorisée
c = ws.new_card("tresor_donjon")
assert c["type"] == "tresor" and c["variante"] == "tresor_donjon" and ws.card_variant(c) == "tresor_donjon"

# ancienne carte V4 (type « standard » d'avant) : renommée selon le style
old = {**ws.new_card("equipement_achete"), "type": "standard"}
old.pop("variante")
f = Path(tempfile.mkdtemp()) / "old.yacmcard"
import json  # noqa: E402
f.write_text(json.dumps(old), encoding="utf-8")
c2 = ws.load_card(f)
assert c2["type"] == "equipement" and ws.card_variant(c2) == "equipement_achete", c2["type"]
assert not render_card(old, p).isNull() and render_card(old, p).size() == render_card(c2, p).size()

# portées
ws.save_style(c, "Perso variante", portee="variante")
ws.save_style(c, "Perso type", portee="type")
ws.save_style(c, "Perso pack", portee="pack")
assert p.styles["perso_variante"]["variante_de"] == "tresor_donjon" and "type" not in p.styles["perso_variante"]
assert p.styles["perso_type"]["type"] == "tresor" and "variante_de" not in p.styles["perso_type"]
assert "type" not in p.styles["perso_pack"] and "etats" not in p.styles["perso_pack"]
u = set(ws.usable_styles(c))
assert {"perso_variante", "perso_type", "perso_pack", "tresor_classique"} <= u and "equipement_base" not in u
u2 = set(ws.usable_styles(ws.new_card("tresor_objectif")))
assert "perso_variante" not in u2 and "perso_type" in u2 and "perso_pack" in u2
u3 = set(ws.usable_styles(ws.new_card("evenement_donjon")))
assert "perso_type" not in u3 and "perso_pack" in u3 and "perso_variante" not in u3
assert "equipement_base" in ws.other_variants(c) and "tresor_classique" not in ws.other_variants(c)

# un style de pack s'applique à un autre type sans toucher ses états
ev = ws.new_card("evenement_donjon")
et = dict(ev["etats"])
ws.apply_style(ev, "perso_pack", {"fond", "couleurs", "polices", "tailles", "placement", "textes"}, False)
assert ev["etats"] == et and ev["style_origine"]["id"] == "perso_pack" and ws.card_variant(ev) == "evenement_donjon"
# changer de variante
ws.apply_style(c, "tresor_objectif", {"fond"}, False)
assert c["variante"] == "tresor_objectif"
# changement de type via une variante d'un autre type
ws.convert_card(c, "equipement_base")
assert c["type"] == "equipement" and c["variante"] == "equipement_base"
print("OK")
