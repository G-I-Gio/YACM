"""Vérifie des decks / cartes (.yacmdeck, .yacmcard) : rendu de chaque carte avec le pack du dépôt et les ressources embarquées du fichier.
Usage : python tools/verifier_decks.py [--pack DOSSIER_PACK] fichier1.yacmdeck fichier2.yacmdeck ...
Signale : exceptions de rendu, avertissements (image introuvable, texte qui déborde), tabulations, fichiers de code compilé embarqués,
et la taille automatique la plus petite du texte principal. Code de sortie 1 s'il y a une exception ou un avertissement."""
import argparse, json, os, sys, tempfile, zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fichiers", nargs="+")
    ap.add_argument("--pack", default=None, help="dossier du pack (défaut : celui nommé dans le fichier, cherché dans PACKS/)")
    a = ap.parse_args()
    from PySide6.QtWidgets import QApplication
    QApplication([])
    from yacm_engine.pack import Pack
    from yacm_engine.graph import render_card
    mauvais = 0
    for f in a.fichiers:
        with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(f) as z:
            z.extractall(tmp)
            noms = z.namelist()
            c = json.load(open(Path(tmp) / "contenu.json", encoding="utf-8"))
            cartes = c.get("cartes") or ({"carte": c["carte"]} if "carte" in c else {})
            pid = (c.get("pack") or {}).get("id", "")
            dossier = Path(a.pack) if a.pack else ROOT / "PACKS" / pid
            pk = Pack(dossier)
            if (Path(tmp) / "pack").is_dir():
                pk.set_layers([Path(tmp) / "pack"])
            pyc = [n for n in noms if "__pycache__" in n or n.endswith(".pyc")]
            tailles, bad = [], []
            for fn, card in cartes.items():
                try:
                    _img, rep = render_card(card, pk, with_report=True)
                except Exception as ex:
                    bad.append((fn, "EXCEPTION " + repr(ex))); continue
                if rep.warnings:
                    bad.append((fn, " · ".join(rep.warnings)))
                if any("\t" in str(v) for v in (card.get("valeurs") or {}).values()):
                    print(f"  tabulation dans {fn}")
                p = [v for k, v in rep.sizes.items() if k in ("regles", "lore")]
                if p:
                    tailles.append((min(p), fn))
            tailles.sort()
            print(f"{Path(f).name} : {len(cartes)} cartes, {len(bad)} problème(s)" + (f", {len(pyc)} fichier(s) de code compilé embarqué(s)" if pyc else "")
                  + (f", texte principal le plus petit : {tailles[0][0]} px ({tailles[0][1]})" if tailles else ""))
            for fn, m in bad[:20]:
                print("   ", fn, m)
            mauvais += len(bad) + (1 if pyc else 0)
    return 1 if mauvais else 0


if __name__ == "__main__":
    sys.exit(main())
