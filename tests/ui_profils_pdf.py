"""Profils d'export PDF, lot 2 : bibliothèque en trois couches (pack, mes profils, fichier), droits du pack, contrôleur de pack, profil du pack
Warhammer Quest, enregistrement / duplication / suppression côté espace de travail, et lecture tolérante de fichiers hostiles."""
import json, os, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as NS
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import bibliotheque_profils as bib, check, impression as imp

tmp = Path(tempfile.mkdtemp())
ws = Workspace(root=ROOT, user=tmp)
assert ws.pack.id == "warhammer_quest", ws.pack.id

# 1. le profil du pack Warhammer Quest : fichier du pack, verrouillé, par défaut ; le contrôleur est content
biblio = ws.profils_pdf()
wq = biblio["wq_papier"]
assert wq["_origine"] == "DATA" and wq["modifiable"] is False and not bib.modifiable(ws.profils_pdf()["wq_papier"])
assert set(wq["sections"]) == {"carte", "papier", "reperes"} and wq["sections"]["papier"]["page"] == "A4" and wq["sections"]["carte"]["dpi"] == 600
assert "calage" not in wq["sections"], "le calage est personnel : jamais dans le profil du pack"
assert bib.profil_defaut(ws.pack)["id"] == "wq_papier" and not check.check_pack(ws.pack), check.check_pack(ws.pack)
assert bib.reglages_du_defaut(ws.pack)["dpi"] == 600 and imp.parametres(ws.pack)["fond_perdu_mm"] == 2.0 and imp.parametres(ws.pack)["visuel_rayon_mm"] == 2.5
assert "impression" not in ws.pack.manifest["export"], "une seule source : le profil du pack"

# 2. mes profils : création, remplacement, duplication, suppression
assert ws.peut_ajouter_profil_pdf()
pid = ws.save_profil_pdf("Mon calage", {"calage": {"calage": True, "calage_mm": [0, -0.5]}, "papier": {"page": "A3", "marge_mm": 4}})
mien = ws.profils_pdf()[pid]
assert mien["_origine"] == "USERDATA" and mien["sections"]["calage"]["calage_mm"] == [0, -0.5] and bib.modifiable(ws.profils_pdf()[pid])
assert Path(mien["_chemin"]).exists() and Path(mien["_chemin"]).parent == Path(ws.pack.user) / "profils_pdf"
assert ws.save_profil_pdf("Mon calage 2", {"calage": {"calage_mm": [1, 1]}}, pid=pid) == pid
assert ws.profils_pdf()[pid]["nom"] == "Mon calage 2" and ws.profils_pdf()[pid]["sections"] == {"calage": {"calage_mm": [1, 1]}}
copie = ws.dupliquer_profil_pdf("wq_papier")
assert ws.profils_pdf()[copie]["nom"].endswith("(copie)") and ws.profils_pdf()[copie]["sections"] == wq["sections"] and bib.modifiable(ws.profils_pdf()[copie])
assert ws.profils_pdf()[copie].get("modifiable") is True, "la copie d'un profil verrouillé est modifiable"
for mauvais in ({}, {"carte": {"dpi": "x"}}, {"inconnue": {"dpi": 3}}):
    try:
        ws.save_profil_pdf("Vide", mauvais); raise SystemExit("profil vide accepté")
    except ValueError:
        pass
assert ws.supprimer_profil_pdf(copie) and copie not in ws.profils_pdf()
assert not ws.supprimer_profil_pdf("wq_papier") and "wq_papier" in ws.profils_pdf() and not ws.supprimer_profil_pdf("absent")

# 3. droits du pack : « ajouter » à faux = plus de création ni de duplication ; mes profils restent modifiables et supprimables
ws.pack.manifest.setdefault("export", {})["pdf"] = {"profil_defaut": "wq_papier", "ajouter": False}
assert not ws.peut_ajouter_profil_pdf()
for appel in (lambda: ws.save_profil_pdf("Nouveau", {"carte": {"dpi": 300}}), lambda: ws.dupliquer_profil_pdf("wq_papier")):
    try:
        appel(); raise SystemExit("création acceptée malgré le pack")
    except PermissionError:
        pass
assert ws.save_profil_pdf("Encore à moi", {"calage": {"calage_mm": [2, 2]}}, pid=pid) == pid
assert ws.supprimer_profil_pdf(pid) and pid not in ws.profils_pdf()
ws.pack.reload()                                                                          # remet le manifeste du pack (le droit retombe à « vrai »)

# 4. couches : un profil de l'utilisateur de même identifiant mais autre contenu garde sa place ; un identique n'apparaît qu'une fois
dossier_user = Path(ws.pack.user) / "profils_pdf"; dossier_user.mkdir(parents=True, exist_ok=True)
(dossier_user / "wq_papier.json").write_text(json.dumps({**{k: wq[k] for k in ("id", "nom", "ordre", "sections")}}), encoding="utf-8")
assert [i for i in ws.profils_pdf() if i.startswith("wq_papier")] == ["wq_papier"], "identique : une seule entrée"
autre = {"id": "wq_papier", "nom": wq["nom"], "sections": {"carte": {"dpi": 150}}}
(dossier_user / "wq_papier.json").write_text(json.dumps(autre), encoding="utf-8")
b = ws.profils_pdf()
assert b["wq_papier"]["_origine"] == "DATA" and b["wq_papier~perso"]["nom"].endswith("(perso)") and b["wq_papier~perso"]["sections"]["carte"]["dpi"] == 150
assert ws.save_profil_pdf("Autre nom", {"carte": {"dpi": 200}}, pid="wq_papier~perso") == "wq_papier~perso"
assert sorted(f.name for f in dossier_user.glob("*.json")) == ["wq_papier.json"], "le remplacement écrit dans le fichier d'origine, sans doublon"
assert ws.profils_pdf()["wq_papier~perso"]["nom"] == "Autre nom" and ws.profils_pdf()["wq_papier~perso"]["sections"]["carte"]["dpi"] == 200
(dossier_user / "wq_papier.json").unlink()
couche = tmp / "couche" / "ressources"; (couche / "profils_pdf").mkdir(parents=True)
(couche / "profils_pdf" / "venu_d_un_deck.json").write_text(json.dumps({"id": "venu", "nom": "Venu d'un deck", "sections": {"papier": {"page": "A5"}}}), encoding="utf-8")
ws.pack.set_layers([couche])
assert ws.profils_pdf()["venu"]["_origine"] == "FICHIER"
ws.pack.set_layers([])
assert "venu" not in ws.profils_pdf()

# 5. fichiers hostiles : jamais d'exception, erreurs signalées, bons profils conservés
for nom, contenu in {"casse.json": "{pas du json", "liste.json": "[1, 2]", "vide.json": "{}", "sans_section.json": json.dumps({"id": "x", "sections": {}}),
                     "gros.json": json.dumps({"id": "gros", "sections": {"carte": {"dpi": 300}}, "bourrage": "x" * 300_000}),
                     "infini.json": '{"id": "inf", "sections": {"carte": {"dpi": Infinity, "fond_perdu_mm": 2}}}',
                     "chemin.json": json.dumps({"id": "../../evasion", "nom": 12, "sections": {"carte": {"dpi": 300}}}),
                     "genre.json": json.dumps({"id": "png", "genre": "png", "sections": {"carte": {"dpi": 300}}})}.items():
    (dossier_user / nom).write_text(contenu, encoding="utf-8")
biblio, erreurs = bib.charger(ws.pack)
assert "wq_papier" in biblio and biblio["inf"]["sections"] == {"carte": {"fond_perdu_mm": 2}}, "Infinity retiré, le reste gardé"
assert "evasion" not in str(list(biblio)) and ".." not in "".join(biblio) and biblio["chemin"]["nom"] == "chemin", list(biblio)
assert "png" not in biblio and "gros" not in biblio and len(erreurs) >= 5, erreurs
for f in dossier_user.glob("*.json"):
    f.unlink()

# 6. contrôleur de pack : section mal formée, fichier du pack illisible, profil par défaut inconnu
faux_dir = tmp / "faux_pack"; (faux_dir / "profils_pdf").mkdir(parents=True)
(faux_dir / "profils_pdf" / "bon.json").write_text(json.dumps({"id": "bon", "sections": {"carte": {"dpi": 300}}}), encoding="utf-8")
(faux_dir / "profils_pdf" / "mauvais.json").write_text("[]", encoding="utf-8")
faux = NS(dir=faux_dir, user=None, layers=[], manifest={"export": {"pdf": {"profil_defaut": "nul_part", "ajouter": "oui"}}})
e = bib.erreurs(faux)
assert any("mauvais.json" in x for x in e) and any("nul_part" in x for x in e) and any("ajouter" in x for x in e), e
assert any("export.pdf" in x for x in bib.erreurs(NS(dir=faux_dir, user=None, layers=[], manifest={"export": {"pdf": []}})))
assert bib.profil_defaut(faux)["id"] == "bon", "profil par défaut inconnu : le premier du pack"
for m in ({}, {"export": "x"}, {"export": {"pdf": 3}}, {"export": {"pdf": {"ajouter": [1], "profil_defaut": []}}}):
    pk = NS(dir=None, user=None, layers=[], manifest=m)
    bib.charger(pk); bib.erreurs(pk); bib.profil_defaut(pk); bib.reglages_du_defaut(pk); bib.droit_ajouter(m)

# 7. profil implicite : pack sans fichier de profil mais avec l'ancienne section export.impression
vieux = NS(dir=tmp / "inexistant", user=None, layers=[], manifest={"export": {"impression": {"taille_mm": [63, 88], "dpi": 400, "visuel_rayon_mm": 0}}})
bv, _ = bib.charger(vieux)
assert list(bv) == ["defaut_pack"] and bv["defaut_pack"]["sections"]["carte"] == {"taille_mm": [63, 88], "dpi": 400, "visuel_arrondi": False}
assert bib.reglages_du_defaut(vieux) == {"taille_mm": [63, 88], "dpi": 400, "visuel_rayon_mm": 0}
assert bib.reglages_du_defaut(NS(dir=None, user=None, layers=[], manifest={})) == {}
print("OK profils pdf lot 2")
