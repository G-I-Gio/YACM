"""Profils d'export PDF (moteur) : sections, validation tolérante, application, écarts, états, embarquement sans calage, profil implicite du pack,
et cohérence avec les clés réellement lues et écrites par la fenêtre d'impression."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from yacm_engine import profils_pdf as P, reglages_impression as R

INF, NAN = float("inf"), float("nan")

# 1. répartition des clés : chaque clé dans une seule section ; la fenêtre n'utilise aucune clé inconnue (dérive détectée ici)
vues = [k for cles in R.SECTIONS.values() for k in cles]
assert len(vues) == len(set(vues)), "une clé est dans deux sections"
assert not set(vues) & set(R.HORS_PROFIL)
connues = set(vues) | set(R.HORS_PROFIL)
lues = set()
for f in (ROOT / "yacm_app").glob("*.py"):
    lues |= set(re.findall(r'cfg\.get\("([a-z_]+)"', f.read_text(encoding="utf-8")))
dialog = (ROOT / "yacm_app" / "dialog_impression.py").read_text(encoding="utf-8")
bloc = dialog[dialog.index('set_config("impression"'):dialog.index("def exporter")]
ecrites = set(re.findall(r'"([a-z_]+)":', bloc)) | {"bord_blanc_mm", "bord_mode", "bord_cotes_mm", "bord_hv_mm"}
assert lues - connues == set() and ecrites - connues == set(), (lues - connues, ecrites - connues)
assert R.SECTION_DE["dpi"] == "carte" and R.SECTION_DE["marge_mm"] == "papier" and R.SECTION_DE["calage_mm"] == "calage" and "source_dos" not in R.SECTION_DE

# 2. profil() : lecture tolérante
bon = {"id": "wq", "nom": "WQ papier", "ordre": 5, "sections": {"carte": {"taille_mm": [60, 90], "dpi": 600, "fond_perdu_mm": 2.0, "inconnu": 1},
       "papier": {"page": "A4", "marge_mm": 5.0, "dpi": 300}, "reperes": {"reperes": True, "reperes_mode": "tirets"}, "calage": {"calage_mm": [0, -0.5]}, "autre": {"x": 1}}}
p = P.profil(bon)
assert p["id"] == "wq" and p["modifiable"] is True and p["genre"] == "pdf" and p["ordre"] == 5
assert p["sections"]["carte"] == {"taille_mm": [60, 90], "dpi": 600, "fond_perdu_mm": 2.0}, p["sections"]["carte"]      # clé inconnue retirée
assert p["sections"]["papier"] == {"page": "A4", "marge_mm": 5.0}, "dpi n'est pas une clé de la section papier"
assert "autre" not in p["sections"] and P.sections_du_profil(p) == ["carte", "papier", "reperes", "calage"]
for mauvais in (None, "x", [], {}, {"sections": "x"}, {"sections": {}}, {"genre": "png", "sections": {"carte": {"dpi": 300}}},
                {"sections": {"carte": {"dpi": "x", "taille_mm": [INF, 1], "marge_mm": NAN}}}):
    assert P.profil(mauvais) is None, mauvais
q = P.profil({"id": "../../x", "nom": 5, "ordre": INF, "modifiable": False, "sections": {"carte": {"dpi": 300, "fond_perdu_mm": INF}}}, "fichier")
assert q["id"] == "fichier" and q["nom"] == "fichier" and q["ordre"] == 1000 and q["modifiable"] is False and q["sections"] == {"carte": {"dpi": 300}}, q

# 3. application : seulement les sections voulues ; les entrées ne sont pas modifiées
r0, o0 = {"dpi": 300, "marge_mm": 3.0, "source_dos": "projet"}, {}
r1, o1 = P.appliquer(r0, o0, p)
assert r0 == {"dpi": 300, "marge_mm": 3.0, "source_dos": "projet"} and o0 == {}
assert r1["dpi"] == 600 and r1["marge_mm"] == 5.0 and r1["source_dos"] == "projet" and r1["calage_mm"] == [0, -0.5]
assert o1 == {"carte": "wq", "papier": "wq", "reperes": "wq", "calage": "wq"}
r2, o2 = P.appliquer(r0, {"calage": "moi"}, p, sections=["carte"])
assert r2["dpi"] == 600 and r2["marge_mm"] == 3.0 and "calage_mm" not in r2 and o2 == {"carte": "wq", "calage": "moi"}
r3, o3 = P.appliquer(r0, {}, P.profil({"id": "c", "sections": {"carte": {"dpi": 150}}}), sections=["papier"])
assert r3 == r0 and o3 == {}, "section absente du profil : rien n'est appliqué"

# 4. écarts et états
assert P.ecarts(r1, p) == {s: False for s in P.sections_du_profil(p)}
r4 = {**r1, "dpi": 599, "marge_mm": 5}
assert P.ecarts(r4, p) == {"carte": True, "papier": False, "reperes": False, "calage": False}, "5 et 5.0 sont égaux ; 600 et 599 non"
assert P.ecarts({}, p)["carte"] is True, "clé absente = écart"
bib = {"wq": p}
assert P.etat(r1, o1, bib) == {"carte": "a_jour", "papier": "a_jour", "reperes": "a_jour", "calage": "a_jour"}
e = P.etat(r4, {"carte": "wq", "papier": "disparu", "reperes": None}, bib)
assert e == {"carte": "modifie", "papier": "introuvable", "reperes": "aucun", "calage": "aucun"}, e
assert P.etat(r1, {"carte": 3, "papier": "wq"}, bib)["carte"] == "aucun"
assert P.etat(r1, {"carte": "wq"}, {"wq": P.profil({"id": "wq", "sections": {"papier": {"page": "A4"}}})})["carte"] == "introuvable", "profil sans cette section"

# 5. extraire (enregistrer comme profil) et embarquement sans calage
x = P.extraire({**r1, "dossier_png": "/tmp/x", "source_dos": "projet"}, ["carte", "calage"], "mien", "Mon profil")
assert set(x["sections"]) == {"carte", "calage"} and "dossier_png" not in str(x) and x["sections"]["carte"]["dpi"] == 600
assert P.extraire({"dpi": 300}, ["papier"], "vide", "Vide") is None
assert set(P.sans_personnel(x)["sections"]) == {"carte"} and set(x["sections"]) == {"carte", "calage"}

# 6. profil implicite du pack (ancienne section export.impression)
imp = {"export": {"impression": {"taille_mm": [60, 90], "fond_perdu_mm": 2, "dpi": 600, "bord_blanc_mm": 4, "coins": "simple", "rayon_coin_mm": 3.5,
                                 "visuel_rayon_mm": 2.5, "reperes_mode": "tirets", "reperes_faces": "verso", "bizarre": 1}}}
d = P.implicite_du_pack(imp)
assert d["id"] == P.ID_DEFAUT_PACK and d["modifiable"] is False and set(d["sections"]) == {"carte", "reperes"}
assert d["sections"]["carte"]["visuel_arrondi"] is True and d["sections"]["carte"]["visuel_rayon_mm"] == 2.5 and d["sections"]["reperes"]["reperes_faces"] == "verso"
assert P.implicite_du_pack({"export": {"impression": {"visuel_rayon_mm": 0, "dpi": 300}}})["sections"]["carte"] == {"dpi": 300, "visuel_arrondi": False}
for rien in ({}, {"export": "x"}, {"export": {"impression": []}}, {"export": {"impression": {}}}, {"export": {"impression": {"dpi": INF}}}, None):
    assert P.implicite_du_pack(rien) is None, rien

# 7. contrôle des nombres : une seule règle (ni booléen, ni Infinity, ni NaN)
from yacm_engine import nombres as N
assert N.fini(0) and N.fini(-1.5) and not any(N.fini(v) for v in (True, False, INF, -INF, NAN, "1", None, [1]))
assert N.positif(0.1) and not N.positif(0) and not N.positif(-1) and not N.positif(INF)
assert N.positif_ou_nul(0) and not N.positif_ou_nul(-0.1) and not N.positif_ou_nul(NAN)
print("OK profils pdf")
