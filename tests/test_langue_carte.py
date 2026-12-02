"""Langue de la carte : les textes imprimés (données du type et textes standard repris par la carte) suivent `carte["langue"]`, pas la langue de l'interface.
Français, langue absente ou non fournie par le pack : rendu identique à celui d'avant ; ce que la carte porte en propre n'est jamais traduit."""
import json, os, shutil, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_engine import langues, styles as sty
from yacm_engine.graph import render_card
from yacm_engine.pack import Pack

# --- briques : copie récursive, clés de dictionnaire intactes, un texte n'est remplacé qu'en entier
T = {"Force": "Strength", "DONJON": "DUNGEON"}
assert langues.traduire_valeur({"a": ["Force", {"Force": "DONJON x", "n": 3}], "b": "DONJON"}, T) == {"a": ["Strength", {"Force": "DONJON x", "n": 3}], "b": "DUNGEON"}

# --- pack de travail : copie du pack Warhammer + une section `cartes` en anglais
tmp = Path(tempfile.mkdtemp())
src = tmp / "warhammer_quest"
shutil.copytree(ROOT / "PACKS" / "warhammer_quest", src, ignore=shutil.ignore_patterns("__pycache__", "images", "polices", "exemples"))
for sub in ("images", "polices"):                                      # ressources lourdes : partagées avec le vrai pack
    os.symlink(ROOT / "PACKS" / "warhammer_quest" / sub, src / sub, target_is_directory=True)
lf = src / "LANG" / "en.json"
obj = json.loads(lf.read_text(encoding="utf-8"))
obj["cartes"] = {"Relancez sur cette table": "Roll again on this table", "DONJON PLUS PROFOND...": "DEEPER INTO THE DUNGEON...",
                 "Piochez une Carte Monstre de Niveau {n+1}": "Draw a Level {n+1} Monster Card"}
lf.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
pk = Pack(src, user=tmp / "user")
assert not pk.errors, pk.errors

# --- déclaration des langues : sans `langues` dans pack.json, les fichiers qui ont une section `cartes` comptent
assert [e["code"] for e in pk.langues()][:2] == ["fr", "en"], pk.langues()
m = json.loads((src / "pack.json").read_text(encoding="utf-8"))
m["langues"] = [{"code": "en", "nom": "English", "etat": "a_relire"}, {"code": "de"}]
(src / "pack.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
pk.reload()
L = {e["code"]: e for e in pk.langues()}
assert list(L) == ["fr", "en", "de"] and L["en"]["etat"] == "a_relire" and L["de"]["etat"] == "partielle" and L["fr"]["etat"] == "complete", L

# --- rendu
card = sty.new_card(pk, "passage_donjon") if "passage_donjon" in pk.styles else None
if card is None:
    sid = next(i for i, s in pk.styles.items() if s.get("type") == "passage_niveau")
    card = sty.new_card(pk, sid)
assert card["type"] == "passage_niveau"
card["valeurs"]["titre_sel.choix"] = "relance"


def rendu(c):
    img, rep = render_card(c, pk, scale=0.3, with_report=True)
    return img, rep


base, _ = rendu(card)
fr, _ = rendu({**card, "langue": "fr"})
assert base == fr                                                    # le français est le rendu d'origine
en, rep_en = rendu({**card, "langue": "en"})
assert en != base and not rep_en.warnings, rep_en.warnings          # le titre fixe est en anglais
xx, rep_xx = rendu({**card, "langue": "xx"})
assert xx == base and any("xx" in w for w in rep_xx.warnings), rep_xx.warnings      # langue inconnue : français + avertissement
es, rep_es = rendu({**card, "langue": "de"})
assert es == base and not rep_es.warnings                           # langue déclarée sans traduction : français, sans avertissement

# --- un texte saisi par l'utilisateur n'est pas touché
libre = {**card, "valeurs": {**card["valeurs"], "titre_sel.choix": "libre", "titre_sel.libre": "Relancez sur cette tablette", "ligne_sel.choix": "aucune"}}
assert rendu({**libre, "langue": "en"})[0] == rendu(libre)[0]
# --- valeurs par défaut d'un nœud (jamais copiées dans la carte) : traduites aussi
from yacm_engine.graph import Ctx, Report, Root
obj["cartes"][" Uniquement"] = " Only"
lf.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
t = pk.types["tresor"]
racine = Root({"valeurs": {}}, pk, t, None, Report(), 768, 1152, 1.0)
c = Ctx(racine, "restriction", {"noeud": "restriction_classe"}, pk.nodes["restriction_classe"])
assert c.v("restriction")["suffixe"] == " Uniquement"                 # français : tel quel
racine._traduction = pk.table_carte("en")
assert c.v("restriction")["suffixe"] == " Only"
racine2 = Root({"valeurs": {}, "langue": "en"}, pk, t, None, Report(), 768, 1152, 1.0)      # la table se lit d'après la langue de la carte
assert Ctx(racine2, "restriction", {"noeud": "restriction_classe"}, pk.nodes["restriction_classe"]).v("restriction")["suffixe"] == " Only"
print("OK test_langue_carte")
