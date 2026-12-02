"""Séries de cartes (moteur) : générateurs, plages / listes, produit cartésien, noms."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yacm_engine import series as s

gens = {"d66": {"type": "des", "des": 2, "faces": 6, "prefixe": "D"}, "partie": {"type": "liste", "valeurs": ["PARTIE 1", "PARTIE 2", "PARTIE 3"]},
        "n": {"type": "entiers", "min": 1, "max": 10, "prefixe": "N"}, "libre": {"type": "libre"}}
V = [{"id": "numero", "libelle": "Numéro", "generateur": "d66"}, {"id": "partie", "libelle": "Partie", "generateur": "partie"},
     {"id": "mot", "libelle": "Mot", "generateur": "libre"}]
d = s.generator_values(gens["d66"])
assert len(d) == 36 and d[0] == "D11" and d[5] == "D16" and d[6] == "D21" and d[-1] == "D66"
assert s.generator_values(gens["n"])[:2] == ["N1", "N2"] and s.generator_values(gens["libre"]) is None
P = lambda spec, g="d66": s.parse_spec(spec, s.generator_values(gens[g]))
assert P("D11-D66") == d and P("D12;D34") == ["D12", "D34"] and P(" d12 - d14 ; D21 ") == ["D12", "D13", "D14", "D21"]
assert P("D12-D14;D13") == ["D12", "D13", "D14"] and P("") == [] and P("PARTIE 2", "partie") == ["PARTIE 2"]
assert P("partie 1-partie 3", "partie") == ["PARTIE 1", "PARTIE 2", "PARTIE 3"]
for bad in ("D17", "D66-D11", "X", "D11-D77"):
    try:
        P(bad); raise SystemExit(f"accepté : {bad}")
    except s.SerieError:
        pass
assert s.parse_spec("a;b;a;c d", None) == ["a", "b", "c d"]

# comme le script GIMP : un lot « unique » + des lots « partie »
lots = [{"nom": "Unique", "valeurs": {"numero": "D11-D66"}},
        {"nom": "P1", "valeurs": {"numero": "D12;D34", "partie": "PARTIE 1"}},
        {"nom": "P2", "valeurs": {"numero": "D12", "partie": "PARTIE 2-PARTIE 3"}}]
out = s.expand(V, lots, gens)
assert len(out) == 36 + 2 + 2 and out[0]["vars"] == {"numero": "D11"} and out[36]["vars"] == {"numero": "D12", "partie": "PARTIE 1"}
assert len({o["cle"] for o in out}) == len(out)
assert s.expand(V, [{"valeurs": {}}, {"valeurs": {"numero": "D11", "partie": "PARTIE 1"}}, {"valeurs": {"numero": "D11", "partie": "partie 1"}}], gens) \
    == [{"lot": "", "vars": {"numero": "D11", "partie": "PARTIE 1"}, "cle": "numero=D11|partie=PARTIE 1", "suffixe": ""}], "lot vide ignoré, doublons retirés"
try:
    s.expand(V, [{"valeurs": {"numero": "D99"}}], gens); raise SystemExit
except s.SerieError as e:
    assert "Numéro" in str(e)
try:
    s.expand(V, [{"valeurs": {"mot": ";".join(str(i) for i in range(6000))}}], gens); raise SystemExit("garde-fou")
except s.SerieError:
    pass
assert s.card_name("{numero} {partie}", {"numero": "D34"}) == "D34" and s.card_name("{numero} {partie}", {"numero": "D34", "partie": "PARTIE 1"}) == "D34 PARTIE 1"
assert s.card_name(None, {"a": "x", "b": "y"}) == "x y"
print("OK")
