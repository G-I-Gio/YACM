"""Langue des cartes d'un projet : réglage du deck, cartes nouvelles et rechargées qui la portent, menu du projet, interface inchangée."""
import json, os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication, QMenu
app = QApplication([])
from yacm_app import ui
from yacm_app.workspace import Workspace
from yacm_engine import i18n

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp)
lang = ws.overlay_dir(ws.pack.id) / "LANG"                                                  # ajouts de l'utilisateur propres au pack
lang.mkdir(parents=True)
(lang / "en.json").write_text(json.dumps({"_code": "en", "_nom": "English", "cartes": {"Relancez sur cette table": "Roll again on this table"}}), encoding="utf-8")
ws = Workspace(user=tmp)                                                                    # relance : le pack relit ses langues
ui.apply_theme(app, tmp / "cache")
w = ui.MainWindow(ws)
w.show()
assert [e["code"] for e in ws.pack.langues()][:2] == ["fr", "en"], ws.pack.langues()
assert ws.langue_cartes() is None and "langue" not in ws.new_card()                       # sans projet : automatique (interface en français)

ws.create_project("Test"); ws.open_project("test")
assert ws.langue_cartes() is None
w.action_new(next(i for i, s in ws.styles.items() if s.get("type") == "passage_niveau"))
w.dirty = False
f = ws.save_new_card(w.card) if hasattr(ws, "save_new_card") else None
if f is None:
    f = ws.project / "carte1.yacmcard"
    ws.save_card(w.card, f)

# menu du projet : « Automatique » (cochée) puis une entrée par langue du pack
m = QMenu()
acts = w._remplir_langues_cartes(m)
assert sorted(acts.values()) == ["auto", "en", "es", "fr"] and [a.isChecked() for a, c in acts.items() if c == "auto"] == [True]
assert not any(a.isChecked() for a, c in acts.items() if c != "auto")

# changement de langue : le deck, la carte ouverte, les cartes nouvelles et rechargées suivent ; la carte n'est pas « modifiée »
i18n_avant = i18n.current()
w._set_langue_cartes("en")
assert ws.langue_cartes() == "en" and w.card["langue"] == "en" and not w.dirty
assert ws.new_card()["langue"] == "en" and ws.load_card(f)["langue"] == "en"
assert i18n.current() == i18n_avant                                                         # la langue de l'interface n'a pas bougé
m2 = QMenu()
assert [a.isChecked() for a, c in w._remplir_langues_cartes(m2).items() if c == "en"] == [True]
assert json.loads((ws.project / "deck.json").read_text(encoding="utf-8"))["langue_cartes"] == "en"

# français choisi à la main : plus de clé `langue` (rendu d'origine), fixé dans le deck
w._set_langue_cartes("fr")
assert ws.langue_cartes() is None and "langue" not in w.card and "langue" not in ws.load_card(f) and "langue" not in ws.new_card()
assert ws.langue_choisie() == "fr"

# automatique : les cartes suivent la langue de l'interface (si le pack la fournit), un choix manuel l'emporte
w._set_langue_cartes("auto")
assert ws.langue_choisie() is None and ws.langue_cartes() is None and "langue" not in w.card      # interface en français
i18n.setup(ws.lang_dirs(), "en")
assert ws.langue_cartes() == "en" and ws.new_card()["langue"] == "en" and ws.load_card(f)["langue"] == "en"
w._set_langue_cartes("auto")
assert w.card["langue"] == "en"
w._set_langue_cartes("fr")                                                                     # choix manuel : le français malgré l'interface en anglais
assert ws.langue_cartes() is None and "langue" not in ws.new_card()
i18n.setup(ws.lang_dirs(), "de")                                                               # langue d'interface que le pack ne fournit pas : français
w._set_langue_cartes("auto")
assert ws.langue_cartes() is None
i18n.setup(ws.lang_dirs(), i18n_avant)
assert ws.langue_cartes() is None

# une carte hors du projet garde sa propre langue
ws.set_langue_cartes("en")
hors = tmp / "hors.yacmcard"
ws.write_copy({**w.card, "langue": "fr"}, hors, "aucun")
assert ws.load_card(hors).get("langue") in (None, "fr")
print("OK ui_langue_carte")
