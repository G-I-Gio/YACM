"""Dépendances : tout module tiers importé par le code est déclaré. L'application, ses extensions et ses tests ne demandent que `requirements.txt` (PySide6) ;
les outils du dossier tools/ peuvent aussi s'appuyer sur `requirements-dev.txt`. Une installation propre (README : PySide6 seul) doit donc faire passer tous les tests."""
import ast, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DISTRIBUTION = {"PIL": "pillow", "shiboken6": "pyside6", "PySide6": "pyside6", "yaml": "pyyaml", "cv2": "opencv-python"}      # nom d'import -> nom de la distribution


def declares(fichier):
    noms = set()
    for ligne in (ROOT / fichier).read_text(encoding="utf-8").splitlines():
        ligne = ligne.split("#")[0].strip()
        if ligne and not ligne.startswith("-"):
            noms.add(re.split(r"[<>=!~\[; ]", ligne)[0].lower().replace("_", "-"))
    return {"pyside6" if n.startswith("pyside6") else n for n in noms}


APP = declares("requirements.txt")
DEV = APP | declares("requirements-dev.txt")
assert APP == {"pyside6"} and {"pillow", "numpy"} <= DEV, (APP, DEV)

fichiers = [p for p in ROOT.rglob("*.py") if not {"ref_v36", ".mypy_cache", "__pycache__", "USERDATA"} & set(p.relative_to(ROOT).parts)]
locaux = {p.stem for p in fichiers} | {p.name for p in ROOT.rglob("*") if p.is_dir()}              # modules du dépôt (y compris ceux des extensions et des outils)
manques = []
for p in fichiers:
    rel = p.relative_to(ROOT)
    permis = DEV if rel.parts[0] == "tools" else APP
    for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
        mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and n.level == 0 and n.module else []
        for m in mods:
            tete = m.split(".")[0]
            if tete in sys.stdlib_module_names or tete in locaux:
                continue
            if DISTRIBUTION.get(tete, tete).lower().replace("_", "-") not in permis:
                manques.append(f"{rel} importe « {tete} », absent de {'requirements-dev.txt' if rel.parts[0] == 'tools' else 'requirements.txt'}")
assert not manques, "\n".join(manques)

# les outils qui s'appuient sur une dépendance de développement le disent clairement quand elle manque (pas de trace d'erreur brute)
for outil in ("recadrer_images_pack.py", "alleger_deck.py"):
    assert "requirements-dev.txt" in (ROOT / "tools" / outil).read_text(encoding="utf-8"), outil
print("OK test_dependances")
