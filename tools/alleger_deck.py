"""Fabrique un deck « allégé » à partir de vrais decks (.yacmdeck) : quelques cartes bien choisies, images réduites.
Sert de jeu d'essai de non-régression (tests/test_deck_reel.py).
Usage : python tools/alleger_deck.py sortie.yacmdeck source1.yacmdeck [source2 ...] [--par-deck 2] [--cote-max 160]
Dans chaque source : la carte au texte le plus long, celle au texte le plus court, puis d'autres réparties au hasard fixe, jusqu'à --par-deck.
Les ressources du pack embarquées (images, polices, types...) sont réunies ; toute image dont un côté dépasse --cote-max est réduite."""
import argparse, io, json, random, sys, zipfile
from pathlib import Path


def _longueur(carte) -> int:
    return sum(len(str(v)) for v in (carte.get("valeurs") or {}).values())


def _pil():
    try:
        from PIL import Image
    except ImportError:                                 # outil de développement : dépendances dans requirements-dev.txt
        raise SystemExit("Dépendance manquante (PIL) : pip install -r requirements-dev.txt")
    return Image


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("sortie")
    ap.add_argument("sources", nargs="+")
    ap.add_argument("--par-deck", type=int, default=2)
    ap.add_argument("--cote-max", type=int, default=160)
    a = ap.parse_args()
    Image = _pil()
    cartes, ressources, base = {}, {}, None
    for src in a.sources:
        with zipfile.ZipFile(src) as z:
            c = json.loads(z.read("contenu.json"))
            if base is None:
                base = {k: v for k, v in c.items() if k != "cartes"}
            tri = sorted(c["cartes"].items(), key=lambda kv: (_longueur(kv[1]), kv[0]))
            choix = [tri[-1], tri[0]] + random.Random(4).sample(tri[1:-1], max(0, min(a.par_deck - 2, len(tri) - 2)))
            stem = Path(src).stem
            for nom, carte in choix[: a.par_deck]:
                cartes[f"{stem}__{nom}"] = carte
            for n in z.namelist():
                if n.startswith("pack/") and not n.endswith("/") and "__pycache__" not in n and not n.endswith(".pyc") and n not in ressources:
                    ressources[n] = z.read(n)
    texte = json.dumps(cartes, ensure_ascii=False)
    sorties = {}
    for n, data in ressources.items():
        if "/images/" in n and n.count("/") >= 3 and Path(n).stem not in texte and "/FONDS/" not in n and "/MEDAILLONS/" not in n:
            continue                                              # illustration d'une carte non retenue
        if n.lower().endswith((".png", ".jpg", ".jpeg")):
            im = Image.open(io.BytesIO(data))
            im.load()
            if max(im.size) > a.cote_max:
                f = a.cote_max / max(im.size)
                im = im.resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS)
                buf = io.BytesIO(); im.save(buf, "PNG", optimize=True); data = buf.getvalue()
        sorties[n] = data
    base["cartes"] = cartes
    with zipfile.ZipFile(a.sortie, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("contenu.json", json.dumps(base, ensure_ascii=False, indent=1))
        for n, d in sorted(sorties.items()):
            z.writestr(n, d)
    print(f"{a.sortie} : {len(cartes)} cartes, {len(sorties)} ressources, {Path(a.sortie).stat().st_size // 1024} Ko")
    return 0


if __name__ == "__main__":
    sys.exit(main())
