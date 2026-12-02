"""Extensions : outils Python ajoutés à l'application, par pack ou globaux (aucune dépendance à Qt).

Une extension est un dossier `extensions/<id>/` d'un pack, ou `USERDATA/EXTENSIONS/<id>/` (globale), avec un `extension.json` :

    {"id": "xcf_import", "nom": "Importeur XCF", "version": "1.0", "auteur": "", "description": "…",
     "entree": "main.py",
     "actions": [{"id": "importer", "libelle": "Importer des cartes XCF…", "fonction": "importer", "portee": "deck"}]}

La découverte ne lit que ce fichier : AUCUN code de l'extension n'est importé tant qu'elle n'est pas autorisée ET qu'on ne lui demande rien.
Une extension s'exécute seulement si : l'interrupteur général est actif ; elle est autorisée (empreinte de TOUS ses fichiers, voir
`confiance`) ou exemptée. L'exemption ne vaut que pour une extension d'un pack livré avec l'application, listée dans le `pack.json`
de ce pack (`extensions_exemptees`: {id: empreinte}) avec l'empreinte totale actuelle de ses fichiers.
"""
from __future__ import annotations

import importlib.util
import json
import logging
import os
import re
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from .confiance import Registre, code_hash

ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
PORTEES = ("aucune", "carte", "selection", "deck")
MANIFESTE = "extension.json"
ERREURS_AVANT_PROPOSITION = 3         # erreurs consécutives après lesquelles on propose de désactiver l'extension
TAILLE_MAX_JOURNAL = 512 * 1024      # au-delà, le journal passe en « .1 » (un seul ancien fichier conservé)
_log = logging.getLogger("yacm")

# états d'une extension
INVALIDE, INTERRUPTEUR, A_AUTORISER, MODIFIEE, AUTORISEE, EXEMPTEE = "invalide", "interrupteur", "a_autoriser", "modifiee", "autorisee", "exemptee"
DESACTIVEE = "desactivee"        # case de l'extension décochée (l'autorisation éventuelle est conservée)


class ExtensionRefusee(PermissionError):
    """Le code de l'extension n'a pas le droit de s'exécuter (interrupteur coupé, non autorisée, modifiée, invalide)."""


class ConflitModules(ImportError):
    """Un module de l'extension porterait le même nom qu'un module déjà chargé (application, bibliothèque standard, autre extension)."""


@dataclass
class Resultat:
    """Issue d'un appel protégé : `ok`, la valeur renvoyée, ou l'erreur (court message, trace complète, fichier journal)."""
    ok: bool
    valeur: object = None
    erreur: str = ""
    trace: str = ""
    journal: Path | None = None
    consecutives: int = 0                 # erreurs consécutives de cette extension (remis à zéro par un succès)
    proposer_desactivation: bool = False


@dataclass
class Extension:
    uid: str                       # identifiant unique : « <pack>:<id> » ou « globale:<id> »
    id: str
    origine: str                   # « pack » | « globale »
    pack_id: str | None
    dir: Path
    manifest: dict = field(default_factory=dict)
    erreurs: list = field(default_factory=list)
    livre: bool = False            # le dossier vient de l'application
    empreinte_exemption: str | None = None   # empreinte listée dans le pack.json du pack livré

    @property
    def nom(self) -> str:
        return str(self.manifest.get("nom") or self.id)

    @property
    def version(self) -> str:
        return str(self.manifest.get("version") or "")

    @property
    def auteur(self) -> str:
        return str(self.manifest.get("auteur") or "")

    @property
    def description(self) -> str:
        return str(self.manifest.get("description") or "")

    @property
    def actions(self) -> list[dict]:
        return list(self.manifest.get("actions") or []) if not self.erreurs else []


def valider(folder: Path, manifest) -> list[str]:
    """Erreurs du manifeste et du dossier (liste vide = valide). Ne lit aucun code."""
    err: list[str] = []
    folder = Path(folder)
    if not isinstance(manifest, dict):
        return [f"{MANIFESTE} : objet JSON attendu"]
    ident = manifest.get("id")
    if not isinstance(ident, str) or not ID_RE.match(ident):
        err.append("id : minuscules, chiffres et _ (2 à 41 caractères, commence par une lettre)")
    elif ident != folder.name:
        err.append(f"id « {ident} » différent du nom du dossier « {folder.name} »")
    entree = manifest.get("entree", "main.py")
    base = folder.resolve()
    if not isinstance(entree, str) or not entree.endswith(".py"):
        err.append("entree : un script .py du dossier")
    else:
        f = (folder / entree).resolve()
        if base not in f.parents:
            err.append("entree : chemin hors du dossier de l'extension")
        elif not f.is_file():
            err.append(f"entree : fichier introuvable ({entree})")
    actions = manifest.get("actions", [])
    if not isinstance(actions, list):
        err.append("actions : liste attendue")
    else:
        seen = set()
        for i, a in enumerate(actions):
            if not isinstance(a, dict) or not ID_RE.match(str(a.get("id", ""))):
                err.append(f"actions[{i}] : « id » valide attendu")
                continue
            if a["id"] in seen:
                err.append(f"actions : id « {a['id']} » en double")
            seen.add(a["id"])
            if not isinstance(a.get("libelle"), str) or not a["libelle"].strip():
                err.append(f"action « {a['id']} » : « libelle » attendu")
            if a.get("portee", "aucune") not in PORTEES:
                err.append(f"action « {a['id']} » : portee parmi {', '.join(PORTEES)}")
            if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", str(a.get("fonction", ""))):
                err.append(f"action « {a['id']} » : « fonction » (nom d'une fonction Python) attendue")
    if folder.is_dir():
        for p in folder.rglob("*"):
            if p.is_symlink():                                 # un lien pourrait sortir du dossier empreint
                err.append(f"lien symbolique refusé : {p.relative_to(folder).as_posix()}")
                break
    return err


def _noms_de_modules(folder: Path, entree: str = "main.py") -> set[str]:
    """Noms de modules de premier niveau que l'extension rend importables (son dossier et `lib/`), sans son script d'entrée
    (celui-ci est chargé sous un nom unique)."""
    out: set[str] = set()
    for base in (folder, folder / "lib"):
        if not base.is_dir():
            continue
        for p in base.iterdir():
            if p.name.startswith(("_", ".")) and p.name != "__init__.py":
                continue
            if p.is_dir() and ((p / "__init__.py").exists() or any(p.glob("*.py")) or p.name.endswith(".libs")):
                out.add(p.name)
            elif p.is_file() and p.suffix.lower() in (".py", ".pyd", ".so"):
                out.add(p.name.split(".")[0])
    out.discard("lib")
    out.discard(Path(entree).stem if "/" not in entree else "")
    return out


class Gestionnaire:
    """Découverte, état, autorisation, chargement et appel des extensions.

    `sources()` -> [("pack", pack_id, dossier), ("globale", None, dossier)] ; `exemptions(pack_id)` -> {id: empreinte} ;
    `livre(dossier)` -> bool (le dossier vient de l'application)."""

    def __init__(self, registre: Registre, sources, exemptions=None, livre=None, journaux=None):
        self.registre = registre
        self.journaux = Path(journaux) if journaux else None   # dossier des journaux d'erreurs (un fichier par extension)
        self._erreurs: dict[str, int] = {}
        self._sources = sources
        self._exemptions = exemptions or (lambda pack_id: {})
        self._livre = livre or (lambda folder: False)
        self._charges: dict[str, dict] = {}            # uid -> {module, chemins, modules, noms}

    # ------------------------------------------------------------------ découverte (aucun code importé)
    def liste(self) -> list[Extension]:
        out: list[Extension] = []
        for origine, pack_id, base in self._sources():
            base = Path(base)
            if not base.is_dir():
                continue
            ex = self._exemptions(pack_id) if origine == "pack" else {}
            for d in sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))):
                f = d / MANIFESTE
                if not f.is_file():
                    continue
                try:
                    manifest = json.loads(f.read_text(encoding="utf-8"))
                except Exception as exc:
                    manifest, errs = {}, [f"{MANIFESTE} illisible : {exc}"]
                else:
                    errs = valider(d, manifest)
                uid = f"{pack_id or 'globale'}:{d.name}"
                out.append(Extension(uid=uid, id=d.name, origine=origine, pack_id=pack_id, dir=d, manifest=manifest if isinstance(manifest, dict) else {},
                                     erreurs=errs, livre=self._livre(d) and origine == "pack", empreinte_exemption=(ex or {}).get(d.name)))
        return out

    def get(self, uid: str) -> Extension | None:
        return next((e for e in self.liste() if e.uid == uid), None)

    # ------------------------------------------------------------------ état
    @property
    def actif(self) -> bool:
        return self.registre.extensions_actives

    def set_actif(self, on: bool) -> None:
        self.registre.set_extensions_actives(on)
        if not on:
            for uid in list(self._charges):
                self.decharger(uid)

    def exemptee(self, ext: Extension) -> bool:
        """Exemption : extension d'un pack livré, listée dans le pack.json avec l'empreinte TOTALE actuelle de ses fichiers."""
        return bool(ext.livre and ext.empreinte_exemption and not ext.erreurs and ext.empreinte_exemption == code_hash(ext.dir, "extension"))

    def info(self, ext: Extension) -> dict:
        i = self.registre.info("extension", ext.uid, ext.dir, livre=False)
        i["exemptee"] = self.exemptee(ext)
        return i

    def etat(self, ext: Extension) -> str:
        if ext.erreurs:
            return INVALIDE
        if not self.actif:
            return INTERRUPTEUR
        if not self.registre.extension_activee(ext.uid):
            return DESACTIVEE
        if self.exemptee(ext):
            return EXEMPTEE
        i = self.registre.info("extension", ext.uid, ext.dir, livre=False)
        if i["approuve"] or not i["scripts"]:
            return AUTORISEE
        return MODIFIEE if i["change"] else A_AUTORISER

    def activee(self, ext: Extension) -> bool:
        return self.registre.extension_activee(ext.uid)

    def set_activee(self, ext: Extension, on: bool) -> None:
        """Coche / décoche l'extension. Décochée : déchargée de la mémoire. Cocher n'autorise rien : l'autorisation reste un acte distinct."""
        self.registre.set_extension_activee(ext.uid, on)
        if not on:
            self.decharger(ext.uid)

    def peut_executer(self, ext: Extension) -> bool:
        return self.etat(ext) in (AUTORISEE, EXEMPTEE)

    def autoriser(self, ext: Extension) -> dict:
        """Mémorise l'autorisation (empreinte actuelle de tous les fichiers)."""
        if ext.erreurs:
            raise ExtensionRefusee("extension invalide : " + "; ".join(ext.erreurs))
        self.raz_erreurs(ext.uid)
        self.decharger(ext.uid)                           # le code approuvé est le code actuel : on ne garde jamais une ancienne version en mémoire
        return self.registre.approve("extension", ext.uid, ext.dir)

    def retirer(self, ext: Extension) -> None:
        """Retire l'autorisation et décharge l'extension."""
        self.registre.revoke("extension", ext.uid)
        self.decharger(ext.uid)
        self.raz_erreurs(ext.uid)

    # ------------------------------------------------------------------ chargement (seulement ici le code est importé)
    def charger(self, ext: Extension):
        etat = self.etat(ext)
        if etat not in (AUTORISEE, EXEMPTEE):
            self.decharger(ext.uid)                       # modifiée, retirée ou interrupteur coupé : plus rien de l'extension ne reste en mémoire
            raise ExtensionRefusee(f"extension « {ext.nom} » non exécutable (état : {etat})")
        if ext.uid in self._charges:
            return self._charges[ext.uid]["module"]
        noms = _noms_de_modules(ext.dir, str(ext.manifest.get("entree", "main.py")))
        for nom in sorted(noms):
            deja = sys.modules.get(nom)
            fichier = Path(getattr(deja, "__file__", "") or "") if deja is not None else None
            if nom in sys.builtin_module_names or nom in sys.stdlib_module_names or (
                    deja is not None and not (fichier and ext.dir.resolve() in fichier.resolve().parents)):
                raise ConflitModules(f"le module « {nom} » de l'extension « {ext.nom} » existe déjà (application ou bibliothèque standard)")
            for uid, c in self._charges.items():
                if nom in c["noms"]:
                    raise ConflitModules(f"le module « {nom} » est déjà fourni par l'extension « {uid} »")
        chemins = [str(ext.dir / "lib"), str(ext.dir)] if (ext.dir / "lib").is_dir() else [str(ext.dir)]
        avant = set(sys.modules)
        for c in reversed(chemins):
            sys.path.insert(0, c)
        try:
            entree = (ext.dir / str(ext.manifest.get("entree", "main.py"))).resolve()
            spec = importlib.util.spec_from_file_location(f"yacm_ext_{ext.uid.replace(':', '_')}", entree)
            if spec is None or spec.loader is None:
                raise ImportError(f"impossible de charger {entree}")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
        except BaseException:
            self._nettoyer(chemins, avant)
            raise
        self._charges[ext.uid] = {"module": mod, "chemins": chemins, "modules": set(sys.modules) - avant, "noms": noms}
        return mod

    @staticmethod
    def _nettoyer(chemins, avant) -> None:
        for c in chemins:
            if c in sys.path:
                sys.path.remove(c)
        for m in set(sys.modules) - set(avant):
            sys.modules.pop(m, None)

    def decharger(self, uid: str) -> None:
        c = self._charges.pop(uid, None)
        if c:
            for m in c["modules"]:
                sys.modules.pop(m, None)
            for p in c["chemins"]:
                if p in sys.path:
                    sys.path.remove(p)

    def charge(self, uid: str) -> bool:
        return uid in self._charges

    # ------------------------------------------------------------------ appel d'une action
    def appeler(self, ext: Extension, action_id: str, ctx):
        """Exécute l'action `action_id` de l'extension avec le contexte `ctx` (accès libre à l'application). Les exceptions
        de l'extension remontent à l'appelant (qui les rattrape et les journalise)."""
        action = next((a for a in ext.actions if a["id"] == action_id), None)
        if action is None:
            raise KeyError(f"action inconnue : {action_id}")
        mod = self.charger(ext)
        fn = getattr(mod, action["fonction"], None)
        if not callable(fn):
            raise AttributeError(f"fonction « {action['fonction']} » introuvable dans l'extension « {ext.nom} »")
        return fn(ctx)

    # ------------------------------------------------------------------ appel protégé : « never break userspace »
    def journal_path(self, ext: Extension) -> Path | None:
        return self.journaux / (ext.uid.replace(":", "_") + ".log") if self.journaux else None

    def _ecrire_journal(self, ext: Extension, action_id: str, erreur: str, trace: str) -> Path | None:
        f = self.journal_path(ext)
        if f is None:
            return None
        try:
            f.parent.mkdir(parents=True, exist_ok=True)
            if f.exists() and f.stat().st_size > TAILLE_MAX_JOURNAL:
                f.replace(f.with_suffix(".log.1"))
            with open(f, "a", encoding="utf-8") as fh:
                fh.write(f"===== {time.strftime('%Y-%m-%d %H:%M:%S')} — {ext.nom} {ext.version} ({ext.uid}), action « {action_id} » =====\n"
                         f"Erreur : {erreur}\n{trace}\n")
            return f
        except OSError:                                              # un journal qui ne s'écrit pas ne doit pas ajouter une erreur
            _log.exception("journal d'extension illisible : %s", f)
            return None

    def appeler_protege(self, ext: Extension, action_id: str, ctx) -> Resultat:
        """Comme `appeler`, mais ne laisse JAMAIS une erreur de l'extension (chargement, action, `sys.exit`…) remonter : elle est écrite
        dans le journal de l'extension, signalée dans le journal de l'application (et avec sa trace dans la console en mode debug),
        et renvoyée dans le `Resultat`. Après `ERREURS_AVANT_PROPOSITION` erreurs de suite, `proposer_desactivation` est vrai."""
        try:
            val = self.appeler(ext, action_id, ctx)
        except (Exception, SystemExit) as exc:
            trace = traceback.format_exc()
            erreur = (f"{type(exc).__name__}: {exc}" if not isinstance(exc, SystemExit)
                      else "l'extension a demandé la fermeture de l'application (ignoré)")
            self._erreurs[ext.uid] = self._erreurs.get(ext.uid, 0) + 1
            f = self._ecrire_journal(ext, action_id, erreur, trace)
            _log.error("extension %s, action %s : %s%s", ext.uid, action_id, erreur, f" (journal : {f})" if f else "")
            if os.environ.get("YACM_DEBUG"):
                sys.stderr.write(f"\n[EXTENSION {ext.uid}] {erreur}\n{trace}\n")
            n = self._erreurs[ext.uid]
            return Resultat(False, None, erreur, trace, f, n, n >= ERREURS_AVANT_PROPOSITION)
        self._erreurs[ext.uid] = 0
        return Resultat(True, val)

    def erreurs_consecutives(self, uid: str) -> int:
        return self._erreurs.get(uid, 0)

    def raz_erreurs(self, uid: str) -> None:
        self._erreurs.pop(uid, None)
