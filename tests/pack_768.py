"""Pack Warhammer Quest tel qu'il était avant le passage à 780×1230 (cartes de 768×1152) : sert aux comparaisons avec la V3.6, faites à ce format.
Les styles, types, `noeud.json` et `pack.json` viennent de `pack_768.json` ; le code des nœuds, les images (sauf celles de `images_768/`), polices et le reste sont ceux du pack actuel."""
import json
import shutil
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
SOURCE = ICI.parent / "PACKS" / "warhammer_quest"


def _images(cible: Path) -> None:
    """Les images du pack actuel, sauf celles refaites pour 780×1230 (médaillons, bandeaux…) : leurs versions d'origine (768×1152) sont dans `images_768/`."""
    for f in (SOURCE / "images").rglob("*"):
        if f.is_file():
            rel = f.relative_to(SOURCE / "images")
            ancienne = ICI / "images_768" / rel
            (cible / rel).parent.mkdir(parents=True, exist_ok=True)
            (cible / rel).symlink_to(ancienne if ancienne.exists() else f)


def dossier_pack_768() -> Path:
    base = Path(tempfile.mkdtemp(prefix="wq768_")) / "warhammer_quest"
    base.mkdir()
    ancien = json.loads((ICI / "pack_768.json").read_text(encoding="utf-8"))
    shutil.copytree(SOURCE / "noeuds", base / "noeuds", ignore=shutil.ignore_patterns("__pycache__"))      # copie : un nœud n'exécute que les scripts de son propre dossier
    for e in SOURCE.iterdir():
        if e.name not in ("styles", "types", "noeuds", "pack.json", "images"):
            (base / e.name).symlink_to(e, target_is_directory=e.is_dir())
    _images(base / "images")
    for chemin, contenu in ancien.items():
        cible = base / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(json.dumps(contenu, ensure_ascii=False, indent=2), encoding="utf-8")
    return base
