"""Partage d'un deck : le calage ne voyage pas, les profils d'origine (à moi) voyagent, conflits à l'ouverture, fichiers hostiles."""
import json, sys, tempfile, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import profils_pdf as P, reglages_impression as R

CALAGE = set(R.SECTIONS["calage"])


def contenu(f):
    with zipfile.ZipFile(f) as z:
        return json.loads(z.read("contenu.json"))


# --- l'expéditeur : un profil à lui (carte + calage), un deck qui s'en sert
a = Workspace(user=Path(tempfile.mkdtemp()))
pid = a.save_profil_pdf("Mon profil", {"carte": {"dpi": 300, "fond_perdu_mm": 3}, "calage": {"calage": True, "calage_mm": [0.0, -0.5]}})
p = a.create_project("Partage"); a.open_project(p.name)
a.save_card(a.new_card("tresor_classique"), p / "carte1.yacmcard")
reglages = {"dpi": 300, "fond_perdu_mm": 3, "calage": True, "calage_mm": [0.0, -0.5], "page": "A4"}
a.memoriser_impression_du_deck(reglages, {"carte": pid, "calage": pid, "papier": "wq_papier"})
for niveau in ("aucun", "minimal", "complet"):
    f = Path(tempfile.mkdtemp()) / "d.yacmdeck"
    a.export_deck_file(f, niveau)
    imp = contenu(f)["deck"]["impression"]
    assert not (set(imp["reglages"]) & CALAGE) and "calage" not in imp["origines"], imp
    assert imp["reglages"]["dpi"] == 300 and imp["origines"]["papier"] == "wq_papier"
    assert set(imp["profils"]) == {pid} and "calage" not in imp["profils"][pid]["sections"] and imp["profils"][pid]["sections"]["carte"]["dpi"] == 300, imp["profils"]
assert a.impression_du_deck()[0]["calage"] is True                  # chez l'expéditeur, rien n'a changé
assert "calage" in a.profils_pdf()[pid]["sections"]

# --- le destinataire : le profil arrive comme profil « du fichier », sans calage ; deck.json ne garde pas la clé `profils`
b = Workspace(user=Path(tempfile.mkdtemp()))
dossier = b.import_deck_file(f)
assert (dossier / "ressources" / "profils_pdf" / f"{pid}.json").is_file()
assert "profils" not in json.loads((dossier / "deck.json").read_text(encoding="utf-8")).get("impression", {})
b.open_project(dossier.name)
recu = b.profils_pdf()[pid]
assert recu["_origine"] == "FICHIER" and "calage" not in recu["sections"], recu
reg, org = b.impression_du_deck()
assert P.etat(reg, org, b.profils_pdf())["carte"] == P.A_JOUR
assert not b.conflits_profils()

# --- conflit : le destinataire a déjà un profil de même identifiant et de contenu différent
def avec_conflit():
    c = Workspace(user=Path(tempfile.mkdtemp()))
    mien = c.save_profil_pdf("Autre", {"carte": {"dpi": 150}})
    d = c.import_deck_file(f)
    ressource = d / "ressources" / "profils_pdf"
    (ressource / f"{pid}.json").rename(ressource / f"{mien}.json")           # même identifiant, autre contenu
    j = json.loads((ressource / f"{mien}.json").read_text(encoding="utf-8")); j["id"] = mien
    (ressource / f"{mien}.json").write_text(json.dumps(j), encoding="utf-8")
    c.open_project(d.name)
    c.memoriser_impression_du_deck({"dpi": 300, "fond_perdu_mm": 3}, {"carte": mien})
    return c, mien

for choix in ("miens", "fichier", "deux"):
    c, mien = avec_conflit()
    cs = c.conflits_profils()
    assert [x["id"] for x in cs] == [mien], cs
    c.resoudre_conflit_profil(mien, choix)
    assert not c.conflits_profils(), choix
    biblio = c.profils_pdf()
    if choix == "miens":
        assert biblio[mien]["sections"]["carte"]["dpi"] == 150 and sum(p["_origine"] == "FICHIER" for p in biblio.values()) == 0
    elif choix == "fichier":
        assert biblio[mien]["sections"]["carte"]["dpi"] == 300 and biblio[mien]["_origine"] == "USERDATA"
    else:
        nouveau = c.impression_du_deck()[1]["carte"]
        assert nouveau != mien and biblio[nouveau]["_origine"] == "FICHIER" and biblio[mien]["sections"]["carte"]["dpi"] == 150, nouveau
        assert P.etat(*c.impression_du_deck(), biblio)["carte"] == P.A_JOUR

# --- fichiers hostiles : profils joints invalides, trop nombreux, identifiants dangereux
hostile = {"x": 5, "../../evil": {"nom": "e", "sections": {"carte": {"dpi": 300}}}, "nan": {"sections": {"carte": {"dpi": float("inf")}}},
           "seul_calage": {"nom": "c", "sections": {"calage": {"calage": True}}}, "ok": {"nom": "ok", "sections": {"carte": {"dpi": 600}, "calage": {"calage": True}}}}
res = P.embarques(hostile)
assert set(res) == {"ok"} and "calage" not in res["ok"]["sections"], res
assert len(P.embarques({f"p{i}": {"nom": "n", "sections": {"carte": {"dpi": 300}}} for i in range(500)})) == P.MAX_EMBARQUES
assert P.embarques([1, 2]) == {} and P.embarques(None) == {}
from yacm_engine import deck_valide
n = deck_valide.normaliser({"impression": {"quantites": {"a": 2}, "reglages": {"dpi": 300}, "origines": {"carte": "x"}, "profils": hostile}}, {})
assert n["impression"]["quantites"] == {"a": 2} and set(n["impression"]["profils"]) == {"ok"}, n
from yacm_app.dialogs import ConflitProfilDialog
c, mien = avec_conflit()
dlg = ConflitProfilDialog(c.conflits_profils()[0], 2); dlg.show(); app.processEvents()
assert dlg.chk_tous.isVisible() and dlg.choix is None
dlg._choisir("deux"); assert dlg.choix == "deux"
from yacm_app import dos_impression as di
assert di.quantites({"impression": {"quantites": {"a": 10**30, "b": 3, "c": -1, "d": True}}}) == {"b": 3}
assert "quantites" not in deck_valide.normaliser({"impression": {"quantites": [1]}}, {})["impression"]
print("OK partage profils lot 5")
