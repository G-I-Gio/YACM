"""Collisions d'identifiants dans l'espace de travail : profil dont l'identifiant diffère du nom de fichier, faux conflit « ~fichier », deck reçu aux identifiants hostiles,
archive de deck démesurée ou aux noms non portables."""
import json, sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import fichiers, noms_portables


def W():
    return Workspace(user=Path(tempfile.mkdtemp()))


def met(base, stem, ident, nom, dpi):
    d = Path(base) / "profils_pdf"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{stem}.json").write_text(json.dumps({"id": ident, "nom": nom, "sections": {"carte": {"dpi": dpi}}}), encoding="utf-8")


# 1. renommer un profil dont le fichier « a.json » déclare l'identifiant « b » : l'identifiant ne change pas (les decks qui le désignent le retrouvent)
w = W()
met(w.pack.user, "a", "b", "Bizarre", 300)
assert "b" in w.profils_pdf()
w.renommer_profil_pdf("b", "Renommé")
assert w.profils_pdf()["b"]["nom"] == "Renommé" and json.loads((Path(w.pack.user) / "profils_pdf" / "a.json").read_text(encoding="utf-8"))["id"] == "b"
assert w.dupliquer_profil_pdf("b") != "b" and len(w.profils_pdf()) >= 3

# 2. faux conflit : un profil du deck dont l'identifiant finit par « ~fichier » n'est pas « l'autre version » de mon profil ; choisir « miens » ne supprime pas ce profil
w = W()
mien = w.save_profil_pdf("Mien", {"carte": {"dpi": 150}})
d = w.create_project("T")
met(Path(d) / "ressources", f"{mien}~fichier", f"{mien}~fichier", "Autre profil du deck", 300)
w.open_project(Path(d).name)
assert w.conflits_profils() == []
w.resoudre_conflit_profil(mien, "miens")                                             # sans conflit : sans effet
assert (Path(d) / "ressources" / "profils_pdf" / f"{mien}~fichier.json").is_file() and f"{mien}~fichier" in w.profils_pdf()

# 3. vrai conflit, trois choix : aucun profil du deck, autre que le jumeau concerné, n'est touché
for choix in ("miens", "fichier", "deux"):
    w = W()
    mien = w.save_profil_pdf("Mien", {"carte": {"dpi": 150}})
    d = w.create_project("T")
    met(Path(d) / "ressources", "jumeau", mien, "Mien v2", 300)
    met(Path(d) / "ressources", "voisin", "voisin", "Voisin", 72)
    w.open_project(Path(d).name)
    assert [c["id"] for c in w.conflits_profils()] == [mien]
    w.resoudre_conflit_profil(mien, choix)
    assert w.conflits_profils() == [] and "voisin" in w.profils_pdf(), choix

# 4. deck reçu aux identifiants hostiles : rien n'échoue, aucun fichier mal nommé, l'identifiant reste celui du deck
w = W()
dossier = Path(tempfile.mkdtemp())
ids = ["con", "a:b", "x?", "Abc", "abc", "a ", "a\nb", "x" * 300, "../x", "ok_1"]
deck = {"impression": {"reglages": {"dpi": 300}, "origines": {}, "profils": {i: {"nom": f"P{n}", "sections": {"carte": {"dpi": 100 + n}}} for n, i in enumerate(ids)}}}
sortie = w.ecrire_profils_embarques(dossier, deck)
assert "profils" not in sortie["impression"]
fichiers_ecrits = sorted((dossier / "ressources" / "profils_pdf").iterdir())
assert len({f.name.lower() for f in fichiers_ecrits}) == len(fichiers_ecrits) and all(noms_portables.nom_portable(f.name) for f in fichiers_ecrits), fichiers_ecrits
lus = {json.loads(f.read_text(encoding="utf-8"))["id"] for f in fichiers_ecrits}
assert lus == {"con", "a:b", "x?", "Abc", "abc", "a ", "ok_1"}, lus               # les identifiants à caractère de contrôle, trop longs ou « ../ » sont refusés

# 5. archive de deck : limites de taille vérifiées avant d'extraire, noms non portables écartés
fichiers.MAX_FILE, fichiers.MAX_TOTAL = 1_000_000, 3_000_000
class Pk:
    dir, user = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
tmp = Path(tempfile.mkdtemp())
def archive(nom, entrees):
    z = tmp / nom
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("contenu.json", json.dumps({"format": 4, "genre": "deck"}))
        for n, data in entrees.items():
            zf.writestr(n, data)
    return z
bombe = archive("bombe.yacmdeck", {"pack/images/bombe.png": b"\0" * 2_000_000})
dest = Path(tempfile.mkdtemp())
try:
    fichiers.extract_assets(bombe, dest, Pk); raise AssertionError("archive démesurée acceptée")
except fichiers.FichierInvalide:
    pass
assert not list(dest.rglob("*.png"))
bon = archive("noms.yacmdeck", {"pack/images/ok.png": b"1", "pack/images/con.png": b"2", "pack/images/a:b.png": b"3", "pack/images/x?.png": b"4",
                                "pack/polices/f.ttf.": b"5", "pack/degrades/d.json": b"{}"})
dest = Path(tempfile.mkdtemp())
assert sorted(fichiers.extract_assets(bon, dest, Pk)) == ["degrades/d.json", "images/ok.png"]


# 6. dégradés : mêmes garanties (aucune entrée n'en écrase une autre ; pas de faux conflit ; le conflit se règle sur le fichier du projet, quel que soit son nom)
def deg(base, stem, ident, nom, couleur):
    d = Path(base) / "degrades"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{stem}.json").write_text(json.dumps({"id": ident, "nom": nom, "stops": [{"pos": 0, "couleur": couleur}, {"pos": 1, "couleur": "#000000"}]}), encoding="utf-8")

w = W()
for i, c in enumerate(("#111111", "#222222", "#333333", "#444444")):
    deg(w.pack.user, f"f{i}", "x", f"X{i}", c)
w.pack.reload()
assert sorted(k for k in w.degrades if k.startswith("x")) == ["x", "x~userdata", "x~userdata2", "x~userdata3"], sorted(w.degrades)

w = W()
d = w.create_project("T")
deg(w.pack.user, "mien", "mien", "Mien", "#aa0000")
deg(Path(d) / "ressources", "v", "mien~fichier", "Autre du deck", "#00aa00")
w.open_project(Path(d).name)
assert w.conflits_degrades() == [] and "mien~fichier" in w.degrades

for choix in ("miens", "fichier", "deux"):
    w = W()
    d = w.create_project("T")
    deg(w.pack.user, "mien", "mien", "Mien", "#aa0000")
    deg(Path(d) / "ressources", "autrenom", "mien", "Mien v2", "#00aa00")
    deg(Path(d) / "ressources", "voisin", "voisin", "Voisin", "#0000aa")
    w.open_project(Path(d).name)
    assert [c["id"] for c in w.conflits_degrades()] == ["mien"], choix
    w.resoudre_conflit_degrade("mien", choix)
    assert w.conflits_degrades() == [] and "voisin" in w.degrades, (choix, sorted(w.degrades))
    assert (choix == "deux") == any(k.startswith("mien_v2") for k in w.degrades), choix
print("ok ui_collisions_ids")
