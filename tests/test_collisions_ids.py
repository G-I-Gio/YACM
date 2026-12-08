"""Collisions d'identifiants et noms de fichiers dangereux (moteur) : profils d'export PDF de couches différentes, identifiants venus d'un deck reçu, noms d'archive."""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yacm_engine import bibliotheque_profils as B, entrees_palette as E, fichiers, noms_portables


class Pack:
    def __init__(self, implicite=None):
        self.dir, self.user, self.layers = (Path(tempfile.mkdtemp()) for _ in range(3))
        self.layers = [self.layers]
        self.manifest = {"export": {"impression": implicite}} if implicite else {}

    def met(self, couche, stem, ident, nom, dpi):
        d = {"data": self.dir, "user": self.user, "fichier": self.layers[0]}[couche] / "profils_pdf"
        d.mkdir(exist_ok=True)
        (d / f"{stem}.json").write_text(json.dumps({"id": ident, "nom": nom, "sections": {"carte": {"dpi": dpi}}}), encoding="utf-8")


# 1. trois profils de même identifiant et de contenus différents dans une couche : aucun n'en écrase un autre
pk = Pack()
for stem, dpi in (("p1", 100), ("p2", 200), ("p3", 300), ("p4", 400)):
    pk.met("user", stem, "x", f"X{dpi}", dpi)
b, _ = B.charger(pk)
assert sorted(b) == ["x", "x~perso", "x~perso2", "x~perso3"] and sorted(p["sections"]["carte"]["dpi"] for p in b.values()) == [100, 200, 300, 400]
assert all(b[i]["_jumeau_de"] == "x" for i in b if i != "x") and "_jumeau_de" not in b["x"]

# 2. le « Défaut du pack » implicite n'est pas masqué par un profil du deck de même identifiant : les deux existent, et c'est un conflit à trancher
pk = Pack({"dpi": 600})
pk.met("fichier", "defaut_pack", "defaut_pack", "Piégé", 72)
b, _ = B.charger(pk)
assert b["defaut_pack"]["_origine"] == "DATA" and b["defaut_pack"]["sections"]["carte"]["dpi"] == 600 and b["defaut_pack~fichier"]["_origine"] == "FICHIER"
assert [c["id"] for c in B.conflits(b)] == ["defaut_pack"]
assert B.profil_defaut(pk)["sections"]["carte"]["dpi"] == 600

# 3. un vrai profil du deck dont l'identifiant finit par « ~fichier » n'est pas pris pour la version d'un des miens
pk = Pack()
pk.met("user", "mien", "mien", "Mien", 150)
pk.met("fichier", "mien~fichier", "mien~fichier", "Autre", 300)
b, _ = B.charger(pk)
assert B.conflits(b) == [] and {"mien", "mien~fichier"} <= set(b)
pk.met("fichier", "mien", "mien", "Mien v2", 200)                     # lui, est bien une autre version de « mien »
b, _ = B.charger(pk)
jumeaux = [i for i, p in b.items() if p.get("_jumeau_de") == "mien"]          # « mien.json » passe avant « mien~fichier.json » : il prend l'identifiant libre
assert [c["id"] for c in B.conflits(b)] == ["mien"] and len(jumeaux) == 1 and B.conflits(b)[0]["fichier"]["nom"] == "Mien v2" and len(b) == 3, sorted(b)

# 4. noms de fichier des profils d'un deck reçu : sûrs partout, uniques à la casse près, identifiant intact dans le fichier
pris: set[str] = set()
noms = [B.nom_de_fichier(i, pris) for i in ("con", "a:b", "x?", "A", "a", "a ", "a.", "é", "nul~x", "Abc", "abc", "bon_id-1", "z" * 100)]
assert noms[3] == "A" and noms[4] != "a" and noms[10] != "abc" and noms[11] == "bon_id-1"
assert len({n.lower() for n in noms}) == len(noms) and all(noms_portables.nom_portable(n + ".json") and len(n) <= 80 for n in noms), noms
assert not any(n.split("~")[0].lower() in noms_portables.NOMS_RESERVES for n in noms)
assert B.nom_de_fichier("con", set()) == B.nom_de_fichier("con", set())          # déterministe

# 5. identifiants lus : pas de caractère de contrôle ni de longueur démesurée (retour au nom du fichier)
for mauvais in ("a\nb", "a\x00b", "a\x1fb", "x" * 121, "../x", "a/b", "a\\b", "", "  ", ".", "~", 5, None, ["x"]):
    assert E.id_sur(mauvais, "repli") == "repli", mauvais
for bon in ("x", "mon profil", "é", "a~perso", "a:b", "x" * 120):
    assert E.id_sur(bon, "repli") == bon, bon

# 6. noms portables d'une archive
for mauvais in ("con", "CON.png", "nul.json", "com1", "a:b", "a?.png", "a*", "a|b", "a<b", "a\"b", "x.", "x ", "", "a\x01", "x" * 121, "lpt9.ttf"):
    assert not noms_portables.nom_portable(mauvais), mauvais
for bon in ("image.png", "Roboto-Regular.ttf", "carte 1.png", "é.png", "connexion.png", "a~b.json", "console.json"):
    assert noms_portables.nom_portable(bon), bon
print("ok test_collisions_ids")

# 7. JSON imbriqué à l'excès : une ValueError (rattrapable par les appelants), jamais un RecursionError
import zipfile
from yacm_engine import json_sur
try:
    json_sur.loads("[" * 150000); raise AssertionError("accepté")
except ValueError:
    pass
assert json_sur.loads('{"a": [1, 2]}') == {"a": [1, 2]}
tmp = Path(tempfile.mkdtemp())
(tmp / "p.yacmprofil").write_text("[" * 150000, encoding="utf-8")
try:
    B.depuis_fichier(tmp / "p.yacmprofil"); raise AssertionError("profil accepté")
except ValueError:
    pass
pk = Pack()
(pk.user / "profils_pdf").mkdir()
(pk.user / "profils_pdf" / "p.json").write_text("[" * 150000, encoding="utf-8")
b, erreurs = B.charger(pk)
assert len(erreurs) == 1 and "p.json" in erreurs[0]
z = tmp / "d.yacmdeck"
with zipfile.ZipFile(z, "w") as zf:
    zf.writestr("contenu.json", "[" * 150000)
try:
    fichiers.read(z); raise AssertionError("deck accepté")
except fichiers.FichierInvalide:
    pass
assert fichiers.format_de(z) is None
print("ok test_collisions_ids (json)")
