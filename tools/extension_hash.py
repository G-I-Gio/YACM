"""Empreinte totale d'une extension livrée avec un pack, pour la liste blanche `extensions_exemptees` de son pack.json.

    python tools/extension_hash.py PACKS/<pack>/extensions/<id>            affiche l'empreinte
    python tools/extension_hash.py PACKS/<pack>/extensions/<id> --ecrire   l'écrit dans PACKS/<pack>/pack.json

À refaire après TOUTE modification d'un fichier de l'extension (le test `tests/test_extensions.py` le rappelle).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yacm_engine.confiance import code_hash  # noqa: E402


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    ext = Path(argv[0]).resolve()
    if not (ext / "extension.json").is_file():
        print(f"{ext} : pas d'extension.json")
        return 1
    h = code_hash(ext, "extension")
    print(h)
    if "--ecrire" in argv:
        pj = ext.parent.parent / "pack.json"
        data = json.loads(pj.read_text(encoding="utf-8"))
        data.setdefault("extensions_exemptees", {})[ext.name] = h
        pj.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"écrit dans {pj}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
