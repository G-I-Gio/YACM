"""Sécurité : le Python d'un pack externe n'est exécuté qu'avec autorisation ; identifiants, chemins et archives piégés refusés."""
import json, os, shutil, sys, tempfile, time, zipfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_app.workspace import Workspace
from yacm_engine import Pack, fichiers, render_card
from yacm_engine.nodes import CodeNotAllowed

tmp = Path(tempfile.mkdtemp())
ws = Workspace(user=tmp / "u")
SHIPPED = ROOT / "PACKS" / "warhammer_quest"

def externe(pid="wq_externe", ver="9.0.0", marker=None):
    """Copie du pack WQ sous un autre id (donc « externe »), avec un nœud espion qui écrit un fichier quand il s'exécute."""
    src = tmp / f"src_{pid}"
    if src.exists():
        shutil.rmtree(src)
    shutil.copytree(SHIPPED, src, ignore=shutil.ignore_patterns("exemples", "__pycache__"))
    m = json.loads((src / "pack.json").read_text(encoding="utf-8"))
    m["id"], m["version"] = pid, ver
    (src / "pack.json").write_text(json.dumps(m), encoding="utf-8")
    if marker:
        d = src / "noeuds" / "espion"
        d.mkdir()
        (d / "noeud.json").write_text(json.dumps({"noeud": "espion", "api": 1, "entrees": {}, "sorties": {}}), encoding="utf-8")
        (d / "rendu.py").write_text(f"from pathlib import Path\nPath(r'{marker}').write_text('exécuté')\ndef rendu(c):\n    return {{}}\n", encoding="utf-8")
    return src

# 1. pack livré : de confiance ; pack externe avec scripts : non
assert ws.code_trusted(SHIPPED) is True
mark = tmp / "marqueur.txt"
src = externe(marker=mark)
assert ws.code_trusted(src) is False
pk = Pack(src, allow_code=False)
try:
    pk.nodes["espion"].rendu(); raise SystemExit("le code s'est exécuté sans autorisation")
except CodeNotAllowed:
    pass
assert not mark.exists()
# un rendu de carte avec des nœuds du pack non autorisés ne plante pas : avertissements, aucune exécution
c = ws.new_card("monstre_parchemin")
img, rep = render_card(c, Pack(src, allow_code=False), with_report=True)
assert any("autoris" in w for w in rep.warnings), rep.warnings
pk.allow_code = True
pk.nodes["espion"].rendu()
assert mark.read_text(encoding="utf-8") == "exécuté"

# 2. autorisation par pack = empreinte des scripts ; modifié -> redemandé ; global ; révocation
ws.install_pack(src, replace=True)
ws.open_pack("wq_externe")
info = ws.code_needs_decision()
assert info and info["scripts"] and not ws.pack.allow_code
ws.allow_code(True)
assert ws.pack.allow_code and ws.code_needs_decision() is None
ws.open_pack("wq_externe")
assert ws.pack.allow_code, "autorisation mémorisée (même empreinte)"
f = next((ws.user / "PACKS" / "wq_externe" / "noeuds" / "espion").glob("rendu.py"))
f.write_text(f.read_text(encoding="utf-8") + "\n# modifié\n", encoding="utf-8")
ws.open_pack("wq_externe")
assert not ws.pack.allow_code and ws.code_info(ws.pack.dir)["change"], "script modifié : autorisation perdue"
ws.allow_code(False, all_packs=True)
assert ws.confiance.tous_les_packs
ws.open_pack("wq_externe"); assert ws.pack.allow_code
ws.revoke_code_trust()
ws.open_pack("wq_externe"); assert not ws.pack.allow_code and not ws.confiance.approved_hash("pack", ws.pack.id)
ws.open_pack("warhammer_quest"); assert ws.pack.allow_code

# 3. chemin du script confiné au dossier du nœud
evil = externe("wq_evil", marker=tmp / "x.txt")
(evil / "noeuds" / "espion" / "noeud.json").write_text(json.dumps({"noeud": "espion", "api": 1, "rendu": "../../../pack.json"}), encoding="utf-8")
pe = Pack(evil, allow_code=True)
try:
    pe.nodes["espion"].rendu(); raise SystemExit("chemin hors du nœud accepté")
except CodeNotAllowed:
    pass

(evil / "noeuds" / "espion" / "noeud.json").write_text(json.dumps({"noeud": "espion", "api": 1, "rendu": "rendu.pyc"}), encoding="utf-8")
(evil / "noeuds" / "espion" / "rendu.pyc").write_bytes(b"x")
pe = Pack(evil, allow_code=True)
try:
    pe.nodes["espion"].rendu(); raise SystemExit(".pyc chargé")
except CodeNotAllowed:
    pass

# 4. identifiants piégés dans un fichier
def fichier(pid, ver="1", extra=None):
    p = tmp / f"f_{abs(hash((pid, ver)))}.yacmcard"
    base = {"format": 4, "genre": "carte", "carte": {"type": "monstre", "valeurs": {}}, "pack": {"id": pid, "version": ver}, "embarque": "complet"}
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("contenu.json", json.dumps(base))
        z.writestr("pack/pack.json", json.dumps({"id": "x"}))
        for k, v in (extra or {}).items():
            z.writestr(k, v)
    return p
for pid in ("../../PACKS/evil", "a/b", "..", "x y", "", "é"):
    for fn in (ws.check_file,):
        try:
            if pid == "":
                continue
            fn(fichier(pid)); raise SystemExit(f"id piégé accepté : {pid!r}")
        except ValueError:
            pass
try:
    ws.check_file(fichier("ok", "1/../../x")); raise SystemExit("version piégée acceptée")
except ValueError:
    pass
assert not (ws.user / "PACKS" / "evil").exists()
# use_file_pack refuse aussi (appel direct, sans passer par check_file)
try:
    ws.use_file_pack(fichier("../../PACKS/evil"), "embarque"); raise SystemExit("use_file_pack a accepté un id piégé")
except ValueError:
    pass
assert not any(p.name.startswith("evil") for p in (ws.user / "PACKS").iterdir())
# pack installé à l'id invalide : ignoré
bad = tmp / "badpack"; (bad).mkdir()
(bad / "pack.json").write_text(json.dumps({"id": "../../zz", "version": "1"}))
shutil.copytree(bad, ws.user / "PACKS" / "badpack")
assert "../../zz" not in ws.available_packs() and "badpack" not in ws.available_packs()

# 5. archives démesurées
big = tmp / "bombe.zip"
with zipfile.ZipFile(big, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("pack.json", json.dumps({"id": "bombe", "version": "1"}))
    with z.open("images/gros.bin", "w", force_zip64=True) as fh:
        chunk = b"\0" * (1024 * 1024)
        for _ in range(450):
            fh.write(chunk)
t0 = time.time()
try:
    ws.install_pack(big); raise SystemExit("archive démesurée acceptée par install_pack")
except fichiers.FichierInvalide:
    pass
emb = tmp / "bombe.yacmcard"
with zipfile.ZipFile(emb, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("contenu.json", json.dumps({"format": 4, "genre": "carte", "carte": {}, "pack": {"id": "bombe", "version": "1"}}))
    z.writestr("pack/pack.json", json.dumps({"id": "bombe", "version": "1"}))
    with z.open("pack/images/gros.bin", "w", force_zip64=True) as fh:
        for _ in range(450):
            fh.write(chunk)
try:
    fichiers.extract_pack(emb, tmp / "out_bombe"); raise SystemExit("archive démesurée extraite")
except fichiers.FichierInvalide:
    pass
assert not (tmp / "out_bombe" / "images" / "gros.bin").exists()
# JSON invalide dans l'archive : erreur propre
j = tmp / "j.yacmcard"
with zipfile.ZipFile(j, "w") as z:
    z.writestr("contenu.json", "{oops")
try:
    fichiers.read(j); raise SystemExit
except fichiers.FichierInvalide:
    pass

# 6. images : ni chemin absolu ni « .. »
pk = ws.pack
assert pk.abspath("/etc/passwd") is None and pk.abspath("../../etc/passwd") is None and pk.abspath("FONDS/../../x.png") is None
assert pk.abspath("FONDS/marbre.png") is not None

# 7. taille de police démesurée : le rendu reste rapide
c = ws.new_card("tresor_classique")
c["valeurs"].update({"flux.lore": "Un texte", "flux.taille_lore": 10**9, "flux.taille_regles": 10**9, "titre.taille": 10**9, "haut.taille": float("nan")})
t0 = time.time(); render_card(c, ws.pack)
assert time.time() - t0 < 5, "rendu trop long avec une taille démesurée"
c["valeurs"].update({"flux.taille_lore": None, "flux.taille_regles": None, "flux.taille_max": 10**9} if "flux.taille_max" in c["valeurs"] else {})
print("OK")
