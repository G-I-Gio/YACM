"""Met à jour LANG/<code>.json : ajoute les textes à traduire trouvés dans le code et dans les JSON de données.

Usage :  python app/tools/i18n_scan.py en          (crée ou complète DATA/LANG/en.json)
         python app/tools/i18n_scan.py en --check  (liste seulement les traductions manquantes / inutiles)
"""
import ast
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CODE = ROOT / "app" / "wqcards"
DATA = ROOT / "DATA"
LANGS = {"en": "English", "es": "Español", "de": "Deutsch", "it": "Italiano"}


def code_keys() -> set[str]:
    keys = set()
    for f in list(CODE.glob("*.py")) + list((DATA / "MODULES").glob("*/*.py")):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("tr", "N_") and n.args:
                a = n.args[0]
                if isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.strip():
                    keys.add(a.value)
    return keys


def data_keys() -> set[str]:
    keys = set()
    for sub in ("STYLES", "DEGRADES", "CLASSES", "MENTIONS", "TYPES"):
        for f in (DATA / sub).glob("*.json"):
            obj = json.loads(f.read_text(encoding="utf-8"))
            for k in ("nom", "groupe"):
                if isinstance(obj.get(k), str):
                    keys.add(obj[k])
            for c in obj.get("classes", []):
                keys.add(c["nom"])
    return keys


def _walk_strings(obj, wanted_keys, out):
    """Textes d'interface dans un JSON de module / de modèle (clés nom, libelle, indice, section)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in wanted_keys and isinstance(v, str) and v.strip() and v != "{nom}" and not v.strip().isdigit():
                out.add(v)
            else:
                _walk_strings(v, wanted_keys, out)
    elif isinstance(obj, list):
        for v in obj:
            _walk_strings(v, wanted_keys, out)


def module_keys() -> set[str]:
    keys: set[str] = set()
    for f in (DATA / "MODULES").glob("*/module.json"):
        _walk_strings(json.loads(f.read_text(encoding="utf-8")), ("nom", "libelle", "indice", "section"), keys)
    for f in (DATA / "TYPES").glob("*.json"):
        t = json.loads(f.read_text(encoding="utf-8"))
        _walk_strings(t.get("modules", []), ("nom", "libelle", "indice", "section"), keys)
    return keys


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    code = args[0] if args else "en"
    path = DATA / "LANG" / f"{code}.json"
    obj = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"_code": code, "_nom": LANGS.get(code, code), "textes": {}}
    textes = obj.setdefault("textes", {})
    wanted = code_keys() | data_keys() | module_keys()
    missing = sorted(k for k in wanted if k not in textes)
    unused = sorted(k for k in textes if k not in wanted)
    empty = sorted(k for k, v in textes.items() if not v)
    print(f"{len(wanted)} textes, {len(missing)} absents, {len(empty)} sans traduction, {len(unused)} inutiles")
    if "--check" in sys.argv:
        for k in missing + empty:
            print("  À TRADUIRE :", k.replace("\n", "\\n"))
        for k in unused:
            print("  INUTILE    :", k.replace("\n", "\\n"))
        return
    for k in missing:
        textes[k] = ""
    obj["textes"] = dict(sorted(textes.items(), key=lambda kv: kv[0].lower()))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print("écrit :", path)


if __name__ == "__main__":
    main()
