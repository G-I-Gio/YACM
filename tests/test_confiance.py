"""Registre de confiance unique : packs et extensions, mêmes règles ; empreintes ; migration des anciennes clés."""
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from yacm_engine.confiance import Registre, code_files, code_hash, binaries, source_key

tmp = Path(tempfile.mkdtemp())
cfg: dict = {}
reg = Registre(lambda: cfg, lambda k, v: cfg.__setitem__(k, v))

# --- fichiers de code : scripts seulement pour un pack ; tout (hors caches) pour une extension
ext = tmp / "ext"; (ext / "lib" / "paquet").mkdir(parents=True); (ext / "__pycache__").mkdir()
(ext / "main.py").write_text("x = 1\n"); (ext / "lib" / "paquet" / "__init__.py").write_text("")
(ext / "lib" / "paquet" / "rapide.pyd").write_bytes(b"MZ\0\0"); (ext / "donnees.json").write_text("{}")
(ext / "__pycache__" / "main.cpython-313.pyc").write_bytes(b"\0")
assert code_files(ext, "pack") == ["lib/paquet/__init__.py", "main.py"]
assert code_files(ext, "extension") == ["donnees.json", "lib/paquet/__init__.py", "lib/paquet/rapide.pyd", "main.py"]
assert binaries(code_files(ext, "extension")) == ["lib/paquet/rapide.pyd"]
h0 = code_hash(ext, "extension")
(ext / "lib" / "paquet" / "rapide.pyd").write_bytes(b"MZ\0\1"); assert code_hash(ext, "extension") != h0   # un binaire modifié change l'empreinte
assert code_hash(ext, "pack") == code_hash(ext, "pack")
# fins de ligne : un fichier de code en CRLF (copie Windows) et le même en LF ont la même empreinte
h1 = code_hash(ext, "extension")
f = next(p for p in ext.rglob("*.py"))
f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n")); assert code_hash(ext, "extension") == h1

# --- une source sans code n'a rien à autoriser
vide = tmp / "vide"; vide.mkdir()
assert reg.trusted("pack", "p0", vide) and reg.needs_decision("pack", "p0", vide) is None

# --- pack externe : refusé, autorisé pour lui seul (empreinte), modifié = redemandé, révoqué
pk = tmp / "pk"; pk.mkdir(); (pk / "rendu.py").write_text("a = 1\n")
assert not reg.trusted("pack", "wq", pk) and reg.needs_decision("pack", "wq", pk)["cle"] == "pack:wq"
reg.approve("pack", "wq", pk)
assert reg.trusted("pack", "wq", pk) and reg.needs_decision("pack", "wq", pk) is None and not reg.tous_les_packs
(pk / "rendu.py").write_text("a = 2\n")
i = reg.info("pack", "wq", pk); assert i["change"] and not i["approuve"] and not reg.trusted("pack", "wq", pk)
reg.approve("pack", "wq", pk); reg.revoke("pack", "wq"); assert not reg.trusted("pack", "wq", pk)

# --- « pour tous les packs » ne s'applique jamais aux extensions
reg.approve("pack", "wq", pk, tous_les_packs=True)
assert reg.tous_les_packs and reg.trusted("pack", "autre", pk)
assert not reg.trusted("extension", "xcf", ext) and not reg.info("extension", "xcf", ext)["global"]
reg.approve("extension", "xcf", ext); assert reg.trusted("extension", "xcf", ext)
(ext / "main.py").write_text("x = 2\n"); assert not reg.trusted("extension", "xcf", ext) and reg.info("extension", "xcf", ext)["change"]
# les décisions d'un pack et d'une extension de même id ne se mélangent pas
reg.approve("pack", "meme", pk); assert not reg.trusted("extension", "meme", ext)

# --- livrée = de confiance (avec ou sans code)
assert reg.trusted("extension", "livree", ext, livre=True)

# --- révoquer tout
reg.revoke_all(); assert not reg.tous_les_packs and not reg.trusted("pack", "wq", pk) and not reg.trusted("extension", "xcf", ext)

# --- migration des anciennes clés (une seule fois)
cfg.clear(); cfg.update({"code_approuve": {"wq_ext": "abc"}, "code_risques_acceptes": True})
reg.migrate_legacy(); assert reg.approved_hash("pack", "wq_ext") == "abc" and reg.tous_les_packs
cfg["confiance"]["autorise"]["pack:wq_ext"] = "zzz"; reg.migrate_legacy(); assert reg.approved_hash("pack", "wq_ext") == "zzz"   # pas de seconde migration
assert source_key("extension", "x") == "extension:x"
print("ok")
