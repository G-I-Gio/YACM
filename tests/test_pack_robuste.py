"""Un pack minimal ou incomplet ne doit pas faire échouer le rendu ni l'ouverture : sans `defauts`, sans `champ_titre`, sans `bibliotheques`,
sans série, sans images, sans styles ni générateurs (passe 4 de l'audit de généricité : `$defauts.police` absent faisait lever une erreur au texte)."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_engine import Pack, render_card
from yacm_engine.draw import POLICE_REPLI
from yacm_engine.styles import new_card
from yacm_app.ui import MainWindow, apply_theme
from yacm_app.workspace import Workspace

SRC = ROOT / "exemples" / "cartes_classiques"

def modifier_pack(d, **cles):
    p = d / "pack.json"; m = json.load(open(p))
    for k in cles.get("retirer", ()): m.pop(k, None)
    json.dump(m, open(p, "w"))
def modifier_type(d, fn):
    p = d / "types" / "carte_jeu.json"; t = json.load(open(p)); fn(t); json.dump(t, open(p, "w"))

CAS = {
    "sans defauts": lambda d: modifier_pack(d, retirer=("defauts",)),
    "sans bibliotheques": lambda d: modifier_pack(d, retirer=("bibliotheques",)),
    "sans generateurs": lambda d: modifier_pack(d, retirer=("generateurs",)),
    "sans export": lambda d: modifier_pack(d, retirer=("export",)),
    "sans champ_titre": lambda d: modifier_type(d, lambda t: t.pop("champ_titre")),
    "sans serie": lambda d: modifier_type(d, lambda t: t.pop("serie")),
    "sans images": lambda d: shutil.rmtree(d / "images"),
    "sans styles": lambda d: shutil.rmtree(d / "styles"),
}
for nom, fn in CAS.items():
    tmp = Path(tempfile.mkdtemp()); root = tmp / "app"
    shutil.copytree(ROOT / "DATA", root / "DATA"); d = root / "PACKS" / "cartes_classiques"; shutil.copytree(SRC, d)
    fn(d)
    ws = Workspace(root=root, user=tmp / "u"); ws.create_project("J"); ws.open_project("j")
    assert not ws.errors, (nom, ws.errors)
    c = new_card(ws.pack, "classique" if "styles" not in nom else None)
    c["valeurs"]["rang.texte"] = "Q"
    img, rep = render_card(c, ws.pack, with_report=True)
    assert (img.width(), img.height()) == (750, 1050)
    assert not rep.warnings, (nom, rep.warnings)                      # aucun nœud n'a échoué (le texte est bien dessiné)
    assert "rang" in rep.sizes and "rang_bas" in rep.sizes, (nom, rep.sizes)
    apply_theme(app, tmp / "c"); w = MainWindow(ws); w.show(); app.processEvents(); w._do_render(); app.processEvents(); w.close()
# sans police déclarée : la police de repli du moteur
tmp = Path(tempfile.mkdtemp()); d = tmp / "p"; shutil.copytree(SRC, d); modifier_pack(d, retirer=("defauts",))
pk = Pack(d); assert pk.police_defaut == POLICE_REPLI and pk.token("$defauts.police") == POLICE_REPLI and pk.token("$defauts.deux_lignes_auto") is False
print("packs incomplets OK")
