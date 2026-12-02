"""Modules : briques de carte déclarées par un manifeste JSON (+ code ou dessin déclaratif facultatif).

    DATA/MODULES/<id>/module.json     manifeste (champs, réglages de style, éléments, paramètres par défaut)
    DATA/MODULES/<id>/render.py       facultatif : fonction render(c) qui dessine l'instance
    DATA/MODULES/<id>/ui.py           facultatif : widgets perso de l'interface (voir interface.py)
    USERDATA/MODULES/<id>/…           mêmes fichiers ; remplace le module livré de même id

Un modèle de carte (DATA/TYPES/*.json) est une liste ordonnée d'instances de modules, du fond vers le dessus :

    "modules": [ {"id": "titre", "module": "texte_fit", "nom": "Titre", "section": "Textes", "params": {…}}, … ]

Les données d'une carte restent rangées là où le manifeste le dit (`lie`, chemin pointé avec {id} = id de l'instance),
ce qui laisse les anciens fichiers .wqcard et le système de styles intacts.

API des scripts de rendu (API_VERSION) : voir la classe C ci-dessous et wqcards/api.py.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from .i18n import tr

API_VERSION = 1


# --------------------------------------------------------------------------- chemins pointés
def get_path(obj, path: str, default=None):
    cur = obj
    for k in path.split("."):
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return default
    return cur


def set_path(obj: dict, path: str, value) -> None:
    keys = path.split(".")
    cur = obj
    for k in keys[:-1]:
        nxt = cur.get(k)
        if not isinstance(nxt, dict):
            nxt = cur[k] = {}
        cur = nxt
    cur[keys[-1]] = value


def fill(path: str, inst_id: str) -> str:
    return path.replace("{id}", inst_id)


# --------------------------------------------------------------------------- registre
class Module:
    def __init__(self, mid: str, manifest: dict, folder: Path, origin: str):
        self.id, self.m, self.dir, self.origin = mid, manifest, folder, origin
        self._render = None
        self._ui = None
        self._loaded = False

    # -- manifeste
    @property
    def nom(self) -> str:
        return self.m.get("nom", self.id)

    def champs(self) -> list[dict]:
        return self.m.get("champs", [])

    def styles(self) -> list[dict]:
        return self.m.get("style", [])

    def elements(self, inst: dict) -> dict[str, dict]:
        """Éléments pilotés par l'instance : {clé: {defaut, actif, actif_defaut}} (clé « {id} » = id de l'instance)."""
        out = {}
        for k, spec in (self.m.get("elements") or {}).items():
            key = fill(k, inst["id"])
            sp = dict(spec) if isinstance(spec, dict) else {"defaut": spec}
            if "actif" in sp:
                sp["actif"] = fill(sp["actif"], inst["id"])
            if k == "{id}" and inst.get("visible"):
                sp["defaut"] = inst["visible"]
            sp.setdefault("defaut", "oui")
            out[key] = sp
        return out

    # -- code
    def _load_py(self, name: str):
        f = self.dir / name
        if not f.exists():
            return None
        spec = importlib.util.spec_from_file_location(f"wqmod_{self.id}_{f.stem}", f)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        return mod

    def render_fn(self):
        if not self._loaded:
            self._loaded = True
            m = self._load_py(self.m.get("script", "render.py"))
            self._render = getattr(m, "render", None) if m else None
            u = self._load_py(self.m.get("ui", "ui.py"))
            self._ui = u
        return self._render

    def ui_module(self):
        self.render_fn()
        return self._ui


def load_modules(root: Path, user: Path, errors: list[str]) -> dict[str, Module]:
    res: dict[str, Module] = {}
    for base, origin in ((root, "DATA"), (user, "USERDATA")):
        d = base / "MODULES"
        if not d.is_dir():
            continue
        for folder in sorted(p for p in d.iterdir() if p.is_dir()):
            f = folder / "module.json"
            if not f.exists():
                continue
            try:
                man = json.loads(f.read_text(encoding="utf-8"))
                mid = man.get("id", folder.name)
                if int(man.get("api", 1)) > API_VERSION:
                    errors.append(f"Module {mid} : API {man['api']} plus récente que celle de l'application")
                    continue
                res[mid] = Module(mid, man, folder, origin)
            except Exception as exc:
                errors.append(f"Module invalide {folder.name} : {exc}")
    return res


# --------------------------------------------------------------------------- modèles : conversion des anciens types
def legacy_modules(t: dict) -> list[dict]:
    """Liste de modules d'un ancien type (sans clé « modules ») : cartes standard ou fiches de monstre."""
    P = lambda k: copy.deepcopy(t.get(k) or {})
    if t.get("famille") == "monstre":
        out = [
            {"id": "fond", "module": "fond"},
            {"id": "objets_dessous", "module": "objets", "params": {"dessus": False}},
            {"id": "degrade_bas", "module": "degrade_bas", "ordre": 60,
             "params": {"rect": t.get("panneau_bas", [5, 511, 758, 634]), "opacite": t.get("panneau_bas_opacite", 1.0)}},
            {"id": "cadre_monstre", "module": "monstre_cadre", "params": {"cadres": P("cadres")}},
            {"id": "niveau", "module": "monstre_niveau", "ordre": 20, "section": "Niveau", "params": P("niveau")},
            {"id": "titre", "module": "texte_fit", "nom": "Titre", "ordre": 10, "section": "Textes", "params": P("titre"),
             "defauts": {"texte": "NOM DU MONSTRE"},
             "champ_ui": {"texte": {"widget": "ligne", "libelle": "Titre"}}},
            {"id": "stats", "module": "monstre_stats", "params": {k: P(k) for k in
                                                                   ("stats", "libelles", "petit", "chiffres", "mise_en_page")}},
            {"id": "or", "module": "monstre_pieces", "params": {"pieces": P("pieces"), "pastille": P("pastille")}},
            {"id": "regles", "module": "monstre_regles", "ordre": 11, "section": "Textes", "params": P("flux")},
            {"id": "monstres", "module": "monstres", "ordre": 30, "section": "", "params": {"max": t.get("max_monstres", 2)}},
            {"id": "objets_dessus", "module": "objets", "params": {"dessus": True}},
        ]
        if not t.get("niveau"):
            out = [i for i in out if i["id"] != "niveau"]
        return out
    return [
        {"id": "fond", "module": "fond"},
        {"id": "objets_dessous", "module": "objets", "params": {"dessus": False}},
        {"id": "bordures", "module": "cadre", "ordre": 60},
        {"id": "pastille", "module": "pastille_or", "ordre": 20, "section": "Pastille d'or", "params": P("pastille")},
        {"id": "restriction", "module": "restriction", "ordre": 30, "section": "Restriction de classe", "params": P("restriction")},
        {"id": "haut", "module": "texte_fit", "nom": "Texte du haut", "ordre": 10, "section": "Textes", "params": P("haut"),
         "champ_ui": {"texte": {"widget": "ligne", "libelle": "Texte du haut"}}},
        {"id": "titre", "module": "texte_fit", "nom": "Titre", "ordre": 11, "section": "Textes", "params": P("titre"),
         "defauts": {"texte": "NOM DE LA CARTE"},
         "champ_ui": {"texte": {"widget": "multiligne", "libelle": "Titre  (Entrée = retour à la ligne forcé, sinon automatique)"}}},
        {"id": "bas", "module": "texte_fit", "nom": "Texte du bas", "ordre": 40, "section": "Texte du bas", "params": P("bas"),
         "champ_ui": {"texte": {"widget": "multiligne", "libelle": "Texte du bas  (Entrée = 2e ligne)", "mentions": True}}},
        {"id": "flux", "module": "flux", "ordre": 12, "section": "Textes", "params": P("flux")},
        {"id": "objets_dessus", "module": "objets", "params": {"dessus": True}},
    ]


# --------------------------------------------------------------------------- contexte de rendu
class Root:
    """État partagé par toutes les instances pendant le rendu d'une carte."""

    def __init__(self, card, data, t, p, rep, W, H, scale):
        self.card, self.data, self.t, self.p, self.rep = card, data, t, p, rep
        self.W, self.H, self.scale = W, H, scale
        self.shared: dict = {}
        self._mask = None
        self._objs = None

    def objs(self):
        if self._objs is None:
            self._objs = [o for o in self.card.get("objets", []) if o.get("visible", True)]
        return self._objs

    def mask(self):
        """(ArtMask | None, marge) des objets « contour » — calculé à la demande."""
        if self._mask is None:
            from .render import build_mask
            self._mask = build_mask(self.objs(), self.data, self.W, self.H)
        return self._mask


class C:
    """Contexte d'une instance de module, passé à render(c)."""

    def __init__(self, root: Root, inst: dict, module: Module):
        self.root, self.inst, self.module = root, inst, module
        self.id = inst["id"]
        self.p, self.rep, self.data, self.card, self.t = root.p, root.rep, root.data, root.card, root.t
        self.W, self.H, self.shared = root.W, root.H, root.shared
        self.app = root.card["apparence"]
        self.params = {**(module.m.get("parametres") or {}), **(inst.get("params") or {})}
        self.nom = inst.get("nom") or module.nom

    # -- données de la carte
    def visible(self, key: str | None = None) -> bool:
        return self.data.el_on(self.card, key or self.id)

    def champ(self, cle: str, defaut=""):
        for ch in self.module.champs():
            if ch["cle"] == cle:
                return get_path(self.card, fill(ch.get("lie", "donnees.{id}." + cle), self.id), defaut)
        return defaut

    def reglage(self, cle: str, defaut=None):
        for st in self.module.styles():
            if st["cle"] == cle:
                return get_path(self.card, fill(st["lie"], self.id), defaut)
        return defaut

    def zone(self, key: str | None = None):
        return (self.app.get("placement") or {}).get(key or self.id)

    def mask(self):
        return self.root.mask()

    def objs(self):
        return self.root.objs()

    def image(self, rel):
        return self.data.image(rel)


# --------------------------------------------------------------------------- dessin déclaratif (modules JSON purs)
def _resolve(c: C, v):
    """Résout les références « $champs.x », « $reglages.x », « $params.x » dans une valeur de dessin."""
    if isinstance(v, str) and v.startswith("$"):
        kind, _, name = v[1:].partition(".")
        if kind == "champs":
            return c.champ(name)
        if kind == "reglages":
            return c.reglage(name)
        if kind == "params":
            return c.params.get(name)
        if kind == "zone":
            return c.zone()
        return None
    if isinstance(v, list):
        return [_resolve(c, x) for x in v]
    return v


def run_dessin(c: C, ops: list[dict]) -> None:
    from .render import draw_fit_text, paint_of
    for op in ops:
        kind = op.get("op")
        a = {k: _resolve(c, v) for k, v in op.items() if k != "op"}
        if kind == "image":
            img = c.image(a.get("fichier"))
            z = a.get("zone")
            if img is not None:
                c.p.drawImage(QRectF(*z) if z else QRectF(0, 0, c.W, c.H), img)
        elif kind == "rect":
            z = a.get("zone") or [0, 0, c.W, c.H]
            c.p.save()
            c.p.setOpacity(float(a.get("opacite", 1.0)))
            c.p.fillRect(QRectF(*z), paint_of(a.get("peinture") or {"type": "couleur", "couleur": a.get("couleur", "#000000")},
                                              z[1], z[1] + z[3]))
            c.p.restore()
        elif kind == "texte_fit":
            z = a.get("zone")
            if z:
                draw_fit_text(c.p, c.rep, c.id, str(a.get("texte") or ""), z, a.get("cfg") or c.params,
                              a.get("police") or "Garamond", a.get("taille"), a.get("peinture"), tr(c.nom))


# --------------------------------------------------------------------------- rendu d'un modèle
def render_model(card: dict, data, t: dict, scale: float = 1.0, with_report: bool = False):
    from .render import Report
    rep = Report()
    W, H = t.get("taille", [768, 1152])
    img = QImage(int(W * scale), int(H * scale), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
    p.scale(scale, scale)
    root = Root(card, data, t, p, rep, W, H, scale)
    for inst in t.get("modules", []):
        mod = data.modules.get(inst["module"])
        if mod is None:
            rep.warnings.append(tr("Module introuvable : {m}", m=inst["module"]))
            continue
        c = C(root, inst, mod)
        try:
            fn = mod.render_fn()
            if fn:
                fn(c)
            elif mod.m.get("dessin"):
                run_dessin(c, mod.m["dessin"])
        except Exception as exc:                      # un module défectueux ne doit pas bloquer toute la carte
            import traceback
            traceback.print_exc()
            rep.warnings.append(tr("Module « {m} » : erreur ({e})", m=inst["id"], e=exc))
    p.end()
    return (img, rep) if with_report else img
