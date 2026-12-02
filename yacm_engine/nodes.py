"""Catalogue de nœuds : un dossier par nœud, `noeud.json` (déclaration) + `rendu.py` (fonction rendu(ctx)).

    yacm_engine/noeuds/<id>/    nœuds fournis avec le moteur (génériques)
    <pack>/noeuds/<id>/         nœuds propres à un pack (remplacent ceux du moteur de même id)

noeud.json :  { "noeud": id, "api": 1, "nom": …, "entrees": {nom: {"type", "defaut", …}}, "sorties": {…},
                "etat": {"defaut": "oui"|"option"|"non", "actif_defaut": bool}, "elements": {sous_clé: {"defaut": …}},
                "rendu": "rendu.py" }

Nœud à blocs : `"blocs": {"defaut": [bloc…], "groupes": {nom: {entrée: spec}}, "elements": {sous_clé: spec}}`. Les entrées « @nom » de `entrees`
sont remplacées, pour chaque bloc de l'instance (`"blocs": [...]` dans le graphe du type ; sinon `defaut`), par le groupe `nom` où
`{id}`, `{libelle}`, `{indice}`… sont remplacés par les champs du bloc. Un pack décrit ainsi autant de blocs qu'il veut, avec ses propres noms.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

from .i18n import tr

NODE_API = 1


class CodeNotAllowed(PermissionError):
    """Le Python d'un pack externe n'a pas été autorisé par l'utilisateur : il n'est pas exécuté."""
BUILTIN = Path(__file__).resolve().parent / "noeuds"
TYPES = {"TEXTE", "NOMBRE", "BOOL", "CHOIX", "COULEUR", "PEINTURE", "POLICE", "IMAGE", "RECT", "POINT", "LISTE",
         "ENREGISTREMENT", "TABLE", "COUCHE", "OBSTACLES", "FOND", "ANY"}


def _subst(v, champs: dict):
    """Remplace « {champ} » dans une structure JSON : une chaîne qui n'est que « {champ} » prend la valeur (typée) du champ."""
    if isinstance(v, str):
        for k, val in champs.items():
            if v == "{" + k + "}":
                return val
        for k, val in champs.items():
            v = v.replace("{" + k + "}", str(val))
        return v
    if isinstance(v, dict):
        return {_subst(k, champs): _subst(x, champs) for k, x in v.items()}
    if isinstance(v, list):
        return [_subst(x, champs) for x in v]
    return v


def expandre(brut: dict, blocs: list[dict] | None = None) -> dict:
    """Spécification d'un nœud à blocs, développée pour la liste de blocs donnée (celle par défaut du nœud sinon)."""
    cfg = brut.get("blocs")
    if not isinstance(cfg, dict):
        return brut
    liste = blocs or cfg.get("defaut") or []
    spec = {k: v for k, v in brut.items() if k not in ("entrees", "elements")}
    spec["blocs_resolus"] = [dict(b) for b in liste]
    entrees: dict = {}
    for nom, sp in (brut.get("entrees") or {}).items():
        if not nom.startswith("@"):
            entrees[nom] = sp
            continue
        for b in liste:
            champs = {"id": b["id"], "libelle": b.get("libelle", b["id"]), "indice": b.get("indice", ""), "hauteur": b.get("hauteur", 100),
                      "gras": b.get("gras", True), "italique": b.get("italique", False), "ratio": b.get("ratio", 1.0)}
            for e, es in (cfg.get("groupes", {}).get(nom[1:]) or {}).items():
                entrees[_subst(e, champs)] = _subst(es, champs)
    spec["entrees"] = entrees
    spec["elements"] = {**(brut.get("elements") or {}),
                        **{b["id"]: _subst(cfg.get("elements", {"{id}": {"defaut": "oui"}}).get("{id}", {"defaut": "oui"}), {"id": b["id"]}) for b in liste}}
    return spec


class Node:
    def __init__(self, spec: dict, folder: Path):
        self.brut = spec
        self.spec, self.dir = expandre(spec), folder
        self.id = spec["noeud"]
        self._fn = None
        self._loaded = False
        self._ui = None
        self._ui_loaded = False
        self._mods: dict = {}
        self.guard = None          # fonction () -> bool pour les nœuds d'un pack externe ; None = nœud du moteur (toujours autorisé)

    def avec_blocs(self, blocs: list[dict]) -> "Node":
        """Copie du nœud développée pour une autre liste de blocs (les scripts chargés sont partagés)."""
        c = copy.copy(self)
        c.spec = expandre(self.brut, blocs)
        return c

    @property
    def nom(self) -> str:
        return self.spec.get("nom", self.id)

    @property
    def entrees(self) -> dict:
        return self.spec.get("entrees", {})

    def etat_defaut(self) -> str:
        return (self.spec.get("etat") or {}).get("defaut", "oui")

    def actif_defaut(self) -> bool:
        return bool((self.spec.get("etat") or {}).get("actif_defaut", True))

    def _load_py(self, name: str):
        """Module Python du dossier du nœud (chargé une seule fois)."""
        if name in self._mods:
            return self._mods[name]
        f = (self.dir / str(name)).resolve()
        if f.suffix != ".py":                                   # ni .pyc ni module binaire : seuls les .py sont listés et empreints
            raise CodeNotAllowed(f"seuls les scripts .py sont chargés : {name}")
        if self.dir.resolve() not in f.parents:                 # « rendu »: "../../x.py" ou chemin absolu : refusé
            raise CodeNotAllowed(f"chemin de script hors du dossier du nœud : {name}")
        if not f.exists():
            return None
        if self.guard is not None and not self.guard():
            raise CodeNotAllowed(f"code du nœud « {self.id} » non autorisé")
        spec = importlib.util.spec_from_file_location(f"yacm_noeud_{self.id}_{f.stem}_{abs(hash(str(f)))}", f)
        if spec is None or spec.loader is None:
            raise ImportError(f"Impossible de charger {f}")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        self._mods[name] = mod
        return mod

    def rendu(self):
        """Fonction rendu(ctx) du nœud. Une erreur de chargement est relancée à chaque appel."""
        if not self._loaded:
            m = self._load_py(self.spec.get("rendu", "rendu.py"))
            self._fn, self._loaded = (getattr(m, "rendu", None) if m else None), True
        return self._fn

    def ui_module(self):
        """Module Python des widgets perso du nœud (`ui.py`, fonction creer(nom, ctx)) ou None."""
        if not self._ui_loaded:
            self._ui, self._ui_loaded = self._load_py(self.spec.get("ui", "ui.py")), True
        return self._ui


def load_nodes(extra: list[Path], errors: list[str]) -> dict[str, Node]:
    """Nœuds du moteur, puis ceux des dossiers `extra` (qui les remplacent)."""
    res: dict[str, Node] = {}
    for base in [BUILTIN, *extra]:
        if not base.is_dir():
            continue
        for folder in sorted(p for p in base.iterdir() if p.is_dir()):
            f = folder / "noeud.json"
            if not f.exists():
                continue
            try:
                spec = json.loads(f.read_text(encoding="utf-8"))
                spec.setdefault("noeud", folder.name)
                if int(spec.get("api", 1)) > NODE_API:
                    errors.append(tr("Nœud {n} : API {api} plus récente que celle de l'application", n=spec["noeud"], api=spec["api"]))
                    continue
                res[spec["noeud"]] = Node(spec, folder)
            except Exception as exc:
                errors.append(tr("Nœud invalide {n} : {e}", n=folder.name, e=exc))
    return res
