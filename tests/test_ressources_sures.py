"""Ressources d'un fichier : (1) un export « minimal » n'embarque jamais un fichier hors du dossier images du pack (« ../ », chemin absolu, lien symbolique) ;
(2) l'import de cartes ne remplace jamais une ressource du projet (police, image, dégradé homonymes) : image copiée sous un autre nom et suivie par les cartes importées,
autre ressource laissée telle quelle, réimport idempotent."""
import os
import sys
import tempfile
import zipfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import fichiers

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
pk = ws.pack

# ---------------------------------------------------------------- 1. export minimal
prive = tmp / "test_private.txt"
prive.write_text("secret", encoding="utf-8")
vraie = next(p for p in sorted((pk.dir / "images").rglob("*")) if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".webp"))
rel_vraie = vraie.relative_to(pk.dir / "images").as_posix()
c = ws.new_card("tresor_classique")
profondeur = len(pk.dir.parts) + 1                                              # assez de « ../ » pour sortir du dossier du pack, où que se trouve le projet
c["valeurs"].update({"a.b": "../" * profondeur + str(prive).lstrip("/\\").replace(":", ""), "c.d": str(prive), "e.f": "..\\..\\test_private.txt",
                     "g.h": rel_vraie, "i.j": "sous/../" + rel_vraie})
lien = pk.dir / "images" / "zz_lien_externe.png"
try:
    lien.symlink_to(prive)
    c["valeurs"]["k.l"] = lien.name
except OSError:
    lien = None                                                                  # pas de lien symbolique ici (Windows sans droit) : le cas n'est pas testable
f = tmp / "min.yacmcard"
try:
    fichiers.write_card(f, c, pk, "minimal")
finally:
    if lien is not None:
        lien.unlink(missing_ok=True)
noms = zipfile.ZipFile(f).namelist()
assert not [n for n in noms if "private" in n or ".." in n], noms
assert "pack/images/" + rel_vraie in noms, "la vraie image du pack doit rester exportée"
assert not any(zipfile.ZipFile(f).read(n) == b"secret" for n in noms if not n.endswith("/")), "aucun fichier extérieur dans l'archive"

# ---------------------------------------------------------------- 2. import sans écrasement
ws.open_project(ws.create_project("Prod").name)
res = ws.project / "ressources"
(res / "polices").mkdir(parents=True)
(res / "images").mkdir(parents=True)
(res / "polices" / "Garamond.ttf").write_bytes(b"POLICE-A")
(res / "images" / "zz_perso.png").write_bytes(b"IMAGE-A")
(res / "images" / "zz_commune.png").write_bytes(b"IDENTIQUE")


def archive(nom, valeur):
    carte = ws.new_card("tresor_classique")
    carte["valeurs"]["x.y"] = valeur
    base = tmp / (nom + "_base.yacmcard")
    fichiers.write_card(base, carte, pk, "aucun")
    sortie = tmp / (nom + ".yacmcard")
    with zipfile.ZipFile(base) as zi, zipfile.ZipFile(sortie, "w") as zo:
        for it in zi.infolist():
            zo.writestr(it, zi.read(it))
        zo.writestr("pack/polices/Garamond.ttf", b"POLICE-B")
        zo.writestr("pack/images/zz_perso.png", b"IMAGE-B")
        zo.writestr("pack/images/zz_commune.png", b"IDENTIQUE")
        zo.writestr("pack/images/zz_neuve.png", b"NEUVE")
    return sortie


a = archive("imp", "zz_perso.png")
b = ws.importer_cartes([a])
assert b["cartes"] == 1 and not b["erreurs"], b
assert (res / "polices" / "Garamond.ttf").read_bytes() == b"POLICE-A", "la police du projet ne doit pas changer"
assert (res / "images" / "zz_perso.png").read_bytes() == b"IMAGE-A", "l'image du projet ne doit pas changer"
assert (res / "images" / "zz_commune.png").read_bytes() == b"IDENTIQUE"
assert (res / "images" / "zz_neuve.png").read_bytes() == b"NEUVE"
assert b["conservees"] == ["polices/Garamond.ttf"] and len(b["renommees"]) == 1, b
nouveau = b["renommees"][0]
assert nouveau.startswith("zz_perso_importe_") and (res / "images" / nouveau).read_bytes() == b"IMAGE-B", nouveau
carte = ws.load_card(b["chemins"][0])
assert carte["valeurs"]["x.y"] == nouveau, "la carte importée doit suivre l'image renommée"
# réimport : même copie réutilisée, rien de nouveau dans le dossier
avant = sorted(p.name for p in (res / "images").iterdir())
b2 = ws.importer_cartes([a])
assert sorted(p.name for p in (res / "images").iterdir()) == avant and b2["renommees"] == [nouveau]
assert (res / "images" / "zz_perso.png").read_bytes() == b"IMAGE-A"
print("OK test_ressources_sures")
