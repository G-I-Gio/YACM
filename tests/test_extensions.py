"""Extensions (E2) : découverte sans exécution, interrupteur général, autorisation par empreinte totale, exemption par liste blanche,
chargement isolé (lib/, collisions), jamais de code dans les fichiers exportés."""
import shutil, json, os, sys, tempfile
from pathlib import Path
os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
from yacm_engine import fichiers
from yacm_engine.confiance import Registre, code_hash
from yacm_engine.extensions import (Gestionnaire, ExtensionRefusee, ConflitModules, INVALIDE, INTERRUPTEUR, DESACTIVEE, A_AUTORISER, MODIFIEE,
                                    AUTORISEE, EXEMPTEE, valider)
from yacm_app.workspace import Workspace

tmp = Path(tempfile.mkdtemp())
spy = tmp / "espion.txt"


COCHER = True


def make(base, ident, body=None, actions=None, lib=None, **manifest):
    d = Path(base) / ident
    d.mkdir(parents=True, exist_ok=True)
    m = {"id": ident, "nom": ident.upper(), "version": "1.0", "entree": "main.py",
         "actions": actions if actions is not None else [{"id": "go", "libelle": "Go", "fonction": "go", "portee": "aucune"}]}
    m.update(manifest)
    (d / "extension.json").write_text(json.dumps(m), encoding="utf-8")
    (d / "main.py").write_text(body if body is not None else f"from pathlib import Path\nPath(r'{spy}').write_text('importé')\n"
                               "def go(ctx):\n    return ('go', ctx)\n", encoding="utf-8")
    for rel, txt in (lib or {}).items():
        p = d / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(txt, encoding="utf-8")
    if COCHER and "gest" in globals():                      # les extensions de test sont cochées d'office (la case est testée à part)
        [reg.set_extension_activee(e.uid, True) for e in gest.liste()]
    return d


cfg: dict = {}
reg = Registre(lambda: cfg, lambda k, v: cfg.__setitem__(k, v))
GL = tmp / "globales"; PK = tmp / "pack_ext"
exempt: dict = {}
livre = {"v": False}
gest = Gestionnaire(reg, lambda: [("pack", "jeu", PK), ("globale", None, GL)], lambda pid: exempt, lambda f: livre["v"])

# --- 1. découverte : manifestes valides et invalides, aucun code importé
make(GL, "outil")
make(PK, "valide")
make(PK, "mauvais_id", nom="x"); (PK / "mauvais_id" / "extension.json").write_text(json.dumps({"id": "Autre", "entree": "main.py"}))
make(PK, "sans_entree", entree="absent.py")
make(PK, "evade", entree="../main.py")
make(PK, "actions_nok", actions=[{"id": "a", "libelle": "A", "fonction": "f", "portee": "partout"}, {"id": "a", "libelle": "", "fonction": "1x"}])
make(PK, "illisible"); (PK / "illisible" / "extension.json").write_text("{pas du json")
make(PK, "lien"); os.symlink(tmp, PK / "lien" / "sortie")
exts = {e.id: e for e in gest.liste()}
assert set(exts) == {"outil", "valide", "mauvais_id", "sans_entree", "evade", "actions_nok", "illisible", "lien"}, set(exts)
assert not exts["outil"].erreurs and not exts["valide"].erreurs and exts["valide"].uid == "jeu:valide" and exts["outil"].uid == "globale:outil"
for bad in ("mauvais_id", "sans_entree", "evade", "actions_nok", "illisible", "lien"):
    assert exts[bad].erreurs, bad
assert exts["valide"].actions and not exts["actions_nok"].actions
assert not spy.exists(), "la découverte ne doit exécuter aucun code"

# --- 2. interrupteur général coupé (défaut) : rien ne se charge
assert not gest.actif and gest.etat(exts["valide"]) == INTERRUPTEUR and gest.etat(exts["lien"]) == INVALIDE
reg.approve("extension", "jeu:valide", exts["valide"].dir)                     # même autorisée…
try:
    gest.charger(exts["valide"]); raise SystemExit("chargé avec l'interrupteur coupé")
except ExtensionRefusee:
    pass
assert not spy.exists()

# --- 3. interrupteur actif mais extension non autorisée
gest.set_actif(True); [reg.set_extension_activee(e.uid, True) for e in gest.liste()]
assert gest.etat(exts["outil"]) == A_AUTORISER
try:
    gest.charger(exts["outil"]); raise SystemExit("chargé sans autorisation")
except ExtensionRefusee:
    pass
assert not spy.exists()
try:
    gest.autoriser(exts["lien"]); raise SystemExit("extension invalide autorisée")
except ExtensionRefusee:
    pass

# --- 4. autorisée : s'exécute à la demande ; modifiée : refusée et déchargée
assert gest.etat(exts["valide"]) == AUTORISEE
assert not spy.exists()                                                         # autorisée ≠ importée : rien ne tourne avant un appel
assert gest.appeler(exts["valide"], "go", "ctx!") == ("go", "ctx!") and spy.exists() and gest.charge("jeu:valide")
(PK / "valide" / "main.py").write_text((PK / "valide" / "main.py").read_text() + "\n# modifié\n")
assert gest.etat(exts["valide"]) == MODIFIEE
try:
    gest.appeler(exts["valide"], "go", None); raise SystemExit("modifiée mais exécutée")
except ExtensionRefusee:
    pass
assert not gest.charge("jeu:valide"), "une extension modifiée est déchargée"
try:
    gest.autoriser(gest.get("jeu:valide"))
    gest.appeler(gest.get("jeu:valide"), "inconnue", None); raise SystemExit("action inconnue acceptée")
except KeyError:
    pass

# --- 4b. case à cocher par extension : l'interrupteur général n'active aucune extension à lui seul
COCHER = False
make(GL, "decochee", body="def go(ctx):\n    return 'ok'\n")
dc = gest.get("globale:decochee")
assert not gest.activee(dc) and gest.etat(dc) == DESACTIVEE and not gest.peut_executer(dc)
try:
    gest.appeler(dc, "go", None); raise SystemExit("extension décochée exécutée")
except ExtensionRefusee:
    pass
gest.autoriser(dc); assert gest.etat(dc) == DESACTIVEE                       # autorisée mais décochée : n'agit pas
gest.set_activee(dc, True); assert gest.etat(dc) == AUTORISEE and gest.appeler(dc, "go", None) == "ok" and gest.charge(dc.uid)
gest.set_activee(dc, False); assert gest.etat(dc) == DESACTIVEE and not gest.charge(dc.uid)             # décocher décharge
gest.set_activee(dc, True); gest.retirer(dc); assert gest.activee(dc) and gest.etat(dc) == A_AUTORISER   # retirer l'autorisation ne touche pas à la case
reg.revoke_all(); gest.set_activee(dc, True); reg.revoke_all(); assert gest.activee(dc)                  # les cases sont des réglages : elles restent
gest.set_activee(dc, False); COCHER = True
shutil.rmtree(dc.dir); 

# --- 5. lib/ : importable pendant que l'extension est chargée, retirée au déchargement ; interrupteur coupé décharge tout
make(GL, "avec_lib", body="import aide_perso\ndef go(ctx):\n    return aide_perso.VALEUR\n", lib={"lib/aide_perso.py": "VALEUR = 42\n"})
e = gest.get("globale:avec_lib"); gest.autoriser(e)
paths0 = list(sys.path)
assert gest.appeler(e, "go", None) == 42 and "aide_perso" in sys.modules and str(e.dir / "lib") in sys.path
gest.set_actif(False)
assert "aide_perso" not in sys.modules and sys.path == paths0 and not gest.charge(e.uid)
gest.set_actif(True); [reg.set_extension_activee(e.uid, True) for e in gest.liste()]

# --- 6. collisions de noms : bibliothèque standard, module déjà chargé, autre extension ; rien ne reste après l'échec
make(GL, "collision", lib={"lib/json.py": "X = 1\n"}); c = gest.get("globale:collision"); gest.autoriser(c)
try:
    gest.charger(c); raise SystemExit("collision avec la bibliothèque standard acceptée")
except ConflitModules:
    pass
assert sys.path == paths0
make(GL, "autre_lib", lib={"lib/aide_perso.py": "VALEUR = 1\n"}); a2 = gest.get("globale:autre_lib"); gest.autoriser(a2)
gest.appeler(e, "go", None)
try:
    gest.charger(a2); raise SystemExit("collision entre extensions acceptée")
except ConflitModules:
    pass
gest.decharger(e.uid)

# --- 7. extension qui plante à l'import : l'erreur remonte, rien ne reste chargé
make(GL, "plante", body="raise RuntimeError('boum')\n"); p = gest.get("globale:plante"); gest.autoriser(p)
n_mod = len(sys.modules)
try:
    gest.charger(p); raise SystemExit("plantage non remonté")
except RuntimeError as exc:
    assert "boum" in str(exc)
assert sys.path == paths0 and not gest.charge(p.uid) and len(sys.modules) == n_mod
make(GL, "sans_fonction", actions=[{"id": "go", "libelle": "Go", "fonction": "absente"}], body="pass\n"); s = gest.get("globale:sans_fonction"); gest.autoriser(s)
try:
    gest.appeler(s, "go", None); raise SystemExit("fonction absente acceptée")
except AttributeError:
    pass

# --- 8. exemption : pack livré + liste blanche + empreinte TOTALE ; jamais sans l'un des trois
ex_dir = make(PK, "exempte"); x = gest.get("jeu:exempte")
h = code_hash(ex_dir, "extension")
exempt.update({"exempte": h}); livre["v"] = True
x = gest.get("jeu:exempte"); assert gest.exemptee(x) and gest.etat(x) == EXEMPTEE and not reg.approved_hash("extension", "jeu:exempte")
spy.unlink(missing_ok=True); assert gest.appeler(x, "go", 1) == ("go", 1)
(ex_dir / "extension.json").write_text((ex_dir / "extension.json").read_text() + " ")           # n'importe quel fichier modifié
assert gest.etat(gest.get("jeu:exempte")) == A_AUTORISER
try:
    gest.charger(gest.get("jeu:exempte")); raise SystemExit("extension exemptée modifiée mais exécutée")
except ExtensionRefusee:
    pass
assert not gest.charge("jeu:exempte")
(ex_dir / "extension.json").write_text((ex_dir / "extension.json").read_text().rstrip())
(ex_dir / "donnee.bin").write_bytes(b"x")                                                       # un fichier ajouté (non script) aussi
assert gest.etat(gest.get("jeu:exempte")) == A_AUTORISER
(ex_dir / "donnee.bin").unlink()
assert gest.etat(gest.get("jeu:exempte")) == EXEMPTEE
livre["v"] = False; assert gest.etat(gest.get("jeu:exempte")) == A_AUTORISER                      # pack non livré : la liste blanche ne compte pas
livre["v"] = True; exempt.clear(); assert gest.etat(gest.get("jeu:exempte")) == A_AUTORISER       # pas listée
exempt["exempte"] = h; gest.set_actif(False); assert gest.etat(gest.get("jeu:exempte")) == INTERRUPTEUR   # l'interrupteur prime
gest.set_actif(True); [reg.set_extension_activee(e.uid, True) for e in gest.liste()]
gx = gest.get("globale:outil"); exempt["outil"] = code_hash(gx.dir, "extension"); assert gest.etat(gx) == AUTORISEE or gest.etat(gx) == A_AUTORISER
assert not gest.exemptee(gx), "une extension globale n'est jamais exemptée"

# --- 9. retirer l'autorisation
gest.autoriser(gx); assert gest.etat(gx) == AUTORISEE
gest.retirer(gx); assert gest.etat(gx) == A_AUTORISER

# --- 10. révoquer toutes les autorisations garde l'interrupteur
reg.revoke_all(); assert reg.extensions_actives and gest.etat(gest.get("globale:outil")) == A_AUTORISER

# --- 11. intégration Workspace : pack externe avec extension, installation, fichiers exportés
ws = Workspace(user=tmp / "u")
SHIPPED = ROOT / "PACKS" / "warhammer_quest"
src = tmp / "src_pack"
shutil.copytree(SHIPPED, src, ignore=shutil.ignore_patterns("exemples", "__pycache__"))
m = json.loads((src / "pack.json").read_text(encoding="utf-8")); m["id"], m["version"] = "wq_ext_x", "9.0.0"
m["extensions_exemptees"] = {"portee": "0" * 64}                                  # liste blanche d'un pack non livré : sans effet
(src / "pack.json").write_text(json.dumps(m), encoding="utf-8")
make(src / "extensions", "portee")
make(ws.user / "EXTENSIONS", "globale_x")
assert not ws.confiance.extensions_actives
ws.install_pack(src); ws.open_pack("wq_ext_x")
lst = {e.uid: e for e in ws.extensions.liste()}
assert {"wq_ext_x:portee", "globale:globale_x"} <= set(lst), set(lst)
ws.extensions.set_actif(True); [ws.extensions.set_activee(e, True) for e in ws.extensions.liste()]
assert ws.extensions.etat(lst["wq_ext_x:portee"]) == A_AUTORISER and not ws.extensions.exemptee(lst["wq_ext_x:portee"])   # arrive désactivée
assert not ws.code_livre(ws.pack.dir) and not ws.code_livre(ws.pack.dir / "extensions" / "portee")
assert ws.code_livre(SHIPPED / "extensions" / "x")                                 # un dossier du pack livré compte comme livré
# les fichiers exportés n'emportent jamais d'extensions
for mode in ("complet", "minimal"):
    files = fichiers.pack_files(ws.pack, mode, [])
    assert not any(k.startswith("extensions/") for k in files), (mode, [k for k in files if k.startswith("extensions")])
# le pack livré : seul l'importeur XCF est exempté, et seulement quand l'interrupteur général est activé
ws.open_pack("warhammer_quest")
ws.extensions.set_actif(False)
assert all(not ws.extensions.peut_executer(e) for e in ws.extensions.liste())                  # l'interrupteur général prime sur l'exemption
ws.extensions.set_actif(True); [ws.extensions.set_activee(e, True) for e in ws.extensions.liste()]
assert [e.uid for e in ws.extensions.liste() if ws.extensions.exemptee(e)] == ["warhammer_quest:importeur_xcf"]
assert all(ws.extensions.peut_executer(e) for e in ws.extensions.liste() if e.id == "importeur_xcf")
ws.extensions.set_actif(False)
print("ok")

# --- 12. packs livrés : chaque extension exemptée existe, est valide et son empreinte totale est à jour (sinon : tools/extension_hash.py)
for pj in sorted((ROOT / "PACKS").glob("*/pack.json")):
    man = json.loads(pj.read_text(encoding="utf-8"))
    ex = man.get("extensions_exemptees", {})
    assert isinstance(ex, dict), pj
    for ident, h in ex.items():
        d = pj.parent / "extensions" / ident
        assert (d / "extension.json").is_file(), f"{pj.parent.name} : extension exemptée « {ident} » introuvable"
        assert not valider(d, json.loads((d / "extension.json").read_text(encoding="utf-8"))), f"{ident} invalide"
        assert code_hash(d, "extension") == h, f"{pj.parent.name}/{ident} : empreinte périmée — python tools/extension_hash.py {d} --ecrire"
print("ok livrés")

# --- 13. appel protégé (E3) : jamais d'exception vers l'appelant, journal dédié, compteur d'erreurs, console en debug
import contextlib, io
from yacm_engine.extensions import ERREURS_AVANT_PROPOSITION, TAILLE_MAX_JOURNAL
J = tmp / "journaux"
reg3 = Registre(lambda: cfg, lambda k, v: cfg.__setitem__(k, v)); reg3.set_extensions_actives(True)
g3 = Gestionnaire(reg3, lambda: [("globale", None, GL)], journaux=J)
make(GL, "protege", body="import sys\nN = {'n': 0}\n"
     "def go(ctx):\n    N['n'] += 1\n    if ctx == 'boum':\n        raise ValueError('pas bon')\n    if ctx == 'exit':\n        sys.exit(2)\n    return ctx\n")
pr = g3.get("globale:protege")
r = g3.appeler_protege(pr, "go", "x")
assert not r.ok and "non exécutable" in r.erreur and r.journal and r.journal.exists()                  # non autorisée : refus journalisé, pas d'exception
g3.raz_erreurs(pr.uid); g3.autoriser(pr)
r = g3.appeler_protege(pr, "go", "ok"); assert r.ok and r.valeur == "ok" and g3.erreurs_consecutives(pr.uid) == 0
r = g3.appeler_protege(pr, "go", "boum")
assert not r.ok and r.erreur == "ValueError: pas bon" and "Traceback" in r.trace and r.consecutives == 1 and not r.proposer_desactivation
txt = r.journal.read_text(encoding="utf-8")
assert "PROTEGE" in txt.upper() and "globale:protege" in txt and "action « go »" in txt and "ValueError: pas bon" in txt and "Traceback" in txt
r = g3.appeler_protege(pr, "go", "exit"); assert not r.ok and "fermeture" in r.erreur and r.consecutives == 2            # sys.exit() est ignoré
r = g3.appeler_protege(pr, "inconnue", None); assert not r.ok and r.erreur.startswith("KeyError") and r.proposer_desactivation and r.consecutives == ERREURS_AVANT_PROPOSITION
r = g3.appeler_protege(pr, "go", "ok"); assert r.ok and g3.erreurs_consecutives(pr.uid) == 0                           # un succès remet le compteur à zéro
g3.appeler_protege(pr, "go", "boum"); g3.autoriser(pr); assert g3.erreurs_consecutives(pr.uid) == 0                    # réautoriser aussi
# erreur de chargement (syntaxe) : rattrapée, rien ne reste chargé
(GL / "protege" / "main.py").write_text("def go(ctx:\n", encoding="utf-8"); g3.autoriser(g3.get("globale:protege"))
r = g3.appeler_protege(g3.get("globale:protege"), "go", None); assert not r.ok and "SyntaxError" in r.erreur and not g3.charge("globale:protege")
# console : la trace n'y va qu'en mode debug
(GL / "protege" / "main.py").write_text("def go(ctx):\n    raise KeyError('x')\n", encoding="utf-8"); g3.autoriser(g3.get("globale:protege"))
pr = g3.get("globale:protege")
os.environ.pop("YACM_DEBUG", None)
err = io.StringIO()
with contextlib.redirect_stderr(err):
    g3.appeler_protege(pr, "go", None)
assert "Traceback" not in err.getvalue()
os.environ["YACM_DEBUG"] = "1"
err = io.StringIO()
with contextlib.redirect_stderr(err):
    g3.appeler_protege(pr, "go", None)
assert "Traceback" in err.getvalue() and "globale:protege" in err.getvalue()
os.environ.pop("YACM_DEBUG", None)
# journal trop gros : l'ancien passe en « .log.1 », un seul est gardé
f = g3.journal_path(pr); f.write_text("x" * (TAILLE_MAX_JOURNAL + 10), encoding="utf-8")
g3.appeler_protege(pr, "go", None)
assert f.with_suffix(".log.1").exists() and f.stat().st_size < 5000
# journal impossible à écrire : pas de seconde erreur
g4 = Gestionnaire(reg3, lambda: [("globale", None, GL)], journaux=Path("/proc/inexistant/journaux"))
r = g4.appeler_protege(g4.get("globale:protege"), "go", None); assert not r.ok and r.journal is None
print("ok protégé")
