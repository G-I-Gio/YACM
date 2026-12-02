"""Conteneurs .yacmcard / .yacmdeck : aller-retour, pack embarqué complet et minimal, protections."""
import os
import sys
import tempfile
import zipfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from yacm_engine import Pack, fichiers, render_card  # noqa: E402
from yacm_engine.styles import new_card  # noqa: E402

pack = Pack(ROOT / "PACKS" / "warhammer_quest")
tmp = Path(tempfile.mkdtemp())
c = new_card(pack, "evenement_donjon")
c["valeurs"]["titre.texte"] = "ESSAI"
sizes = {}
for emb in ("aucun", "minimal", "complet"):
    f = tmp / f"c_{emb}.yacmcard"
    fichiers.write_card(f, c, pack, emb)
    sizes[emb] = f.stat().st_size
    data = fichiers.read(f)
    assert data["carte"] == c and data["pack"]["id"] == "warhammer_quest" and data["embarque"] == emb
    assert fichiers.has_embedded_pack(f) == (emb != "aucun")
print("tailles :", sizes)
assert sizes["aucun"] < sizes["minimal"] < sizes["complet"], sizes

# le pack minimal suffit pour rendre la carte à l'identique
dest = fichiers.extract_pack(tmp / "c_minimal.yacmcard", tmp / "x_min")
p2 = Pack(dest)
assert set(p2.types) == {"evenement"} and set(p2.styles) == {"evenement_donjon"}, (set(p2.types), set(p2.styles))
a, b = render_card(c, pack), render_card(c, p2)
assert bytes(a.constBits()) == bytes(b.constBits()), "rendu différent avec le pack minimal"
# le pack complet contient tout
p3 = Pack(fichiers.extract_pack(tmp / "c_complet.yacmcard", tmp / "x_full"))
assert set(p3.types) == set(pack.types) and set(p3.styles) == set(pack.styles)
assert fichiers.embedded_has_code(tmp / "c_complet.yacmcard") and not fichiers.embedded_has_code(tmp / "c_aucun.yacmcard")

# deck
f = tmp / "d.yacmdeck"
fichiers.write_deck(f, {"nom": "Mon deck", "ordre": ["a.yacmcard"]}, {"a.yacmcard": c, "b.yacmcard": new_card(pack, "tresor_classique")}, pack, "minimal")
d = fichiers.read(f)
assert d["genre"] == "deck" and set(d["cartes"]) == {"a.yacmcard", "b.yacmcard"}
p4 = Pack(fichiers.extract_pack(f, tmp / "x_deck"))
assert set(p4.types) == {"tresor", "evenement"} and p4.abstraits == {"standard"}

# protections
bad = tmp / "bad.yacmcard"
with zipfile.ZipFile(bad, "w") as zf:
    zf.writestr("contenu.json", "{}")
    zf.writestr("pack/../../evil.txt", "x")
    zf.writestr("pack/pack.json", "{}")
try:
    fichiers.extract_pack(bad, tmp / "x_bad")
    raise SystemExit("extraction dangereuse non refusée")
except fichiers.FichierInvalide as e:
    print("refusé :", e)
old = tmp / "ancien.yacmcard"
old.write_text('{"version": 2, "type": "carte_standard"}', encoding="utf-8")
try:
    fichiers.read(old)
    raise SystemExit("ancien format accepté")
except fichiers.FichierInvalide as e:
    print("refusé :", e)
print("OK")
