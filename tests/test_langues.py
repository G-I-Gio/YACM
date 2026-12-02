"""Garde-fou des traductions : aucun nouveau texte visible hors de `tr()`, aucun nouvel appel `tr(variable)` (cliquet `tests/langues_base.json`), langues déclarées
par le pack présentes, fichiers de langue valides, section `cartes` sans clé inconnue."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import langues as L

# 1. cliquet : le code ne reçoit pas de nouveau texte non traduisible
itf = L.textes_interface()
pb = L.verifier(itf)
assert not pb, "\n".join(pb)

# 2. les fichiers de langue sont du JSON valide, avec leur code et leur nom
pack = ROOT / "PACKS" / "warhammer_quest"
for d in (ROOT / "DATA" / "LANG", pack / "LANG"):
    for f in sorted(d.glob("*.json")):
        obj = json.loads(f.read_text(encoding="utf-8"))
        assert isinstance(obj, dict) and (f.stem == "fr" or (obj.get("_code") == f.stem and obj.get("_nom"))), f
        assert all(isinstance(k, str) and isinstance(v, str) for k, v in (obj.get("textes") or {}).items()), f
        assert all(isinstance(k, str) and isinstance(v, str) for k, v in (obj.get("cartes") or {}).items()), f

# 3. toute langue déclarée par le pack a son fichier ; toute clé de `cartes` désigne un texte de carte réel (faute de frappe sinon)
manifeste = json.loads((pack / "pack.json").read_text(encoding="utf-8"))
cands = L.textes_cartes(pack)
for e in manifeste.get("langues") or []:
    assert (pack / "LANG" / f"{e['code']}.json").exists(), f"langue déclarée sans fichier : {e['code']}"
for code in L.langues_trouvees(pack):
    cov = L.couverture(code, pack, itf)
    assert not cov["cartes"]["orphelins"], (code, cov["cartes"]["orphelins"])
# 4. une traduction garde les variables de son texte ({n}, {e:.1f}…), sinon `tr()` retombe sur le français ; elle garde aussi ses sauts de ligne
import re
PH = lambda t: sorted(re.findall(r"\{[^{}]*\}", t))
for d in (ROOT / "DATA" / "LANG", pack / "LANG"):
    for f in sorted(d.glob("*.json")):
        obj = json.loads(f.read_text(encoding="utf-8"))
        for section in ("textes", "cartes"):
            for k, v in (obj.get(section) or {}).items():
                assert PH(k) == PH(v), f"{f.name} [{section}] variables différentes : {k!r} → {v!r}"
                assert k.count("\n") == v.count("\n"), f"{f.name} [{section}] sauts de ligne différents : {k!r}"

# 5. une langue marquée « complete » (`"_etat": "complete"` dans DATA/LANG/<code>.json) traduit tout texte de l'interface et du pack : un nouveau `tr()` sans traduction fait échouer ce test
for f in sorted((ROOT / "DATA" / "LANG").glob("*.json")):
    if json.loads(f.read_text(encoding="utf-8")).get("_etat") == "complete":
        cov = L.couverture(f.stem, pack, itf)
        for section in ("interface", "pack"):
            assert not cov[section]["manquants"], f"{f.stem} : {len(cov[section]['manquants'])} texte(s) {section} sans traduction, par exemple {cov[section]['manquants'][:5]}"

# 6. les cartes d'une langue déclarée « complete » par le pack n'ont plus de manquant, et chaque image traduite (clé = chemin d'image) existe
decl = json.loads((pack / "pack.json").read_text(encoding="utf-8")).get("langues") or []
for e in decl:
    cov = L.couverture(e["code"], pack, itf)["cartes"]
    if e.get("etat") == "complete":
        assert not cov["manquants"], f"{e['code']} : textes de carte sans traduction {cov['manquants'][:5]}"
    cartes = json.loads((pack / "LANG" / f"{e['code']}.json").read_text(encoding="utf-8")).get("cartes") or {}
    for k, v in cartes.items():
        if k.lower().endswith(".png"):
            assert (pack / "images" / k).is_file() and (pack / "images" / v).is_file(), f"image traduite introuvable : {k!r} → {v!r}"
print("OK test_langues")
