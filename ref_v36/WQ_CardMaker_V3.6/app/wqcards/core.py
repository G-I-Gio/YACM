"""Données, ressources, styles et modèle de carte (V2).

Deux dossiers racines :
  DATA      = livré avec l'outil (polices, fonds, types, styles, dégradés, classes, mentions)
  USERDATA  = tout ce que l'utilisateur crée (cartes, exports, styles, dégradés, images, mentions…)
USERDATA a priorité sur DATA : un fichier de même nom dans USERDATA remplace celui de DATA.
"""
from __future__ import annotations

import copy
import json
import os
import re
import time
from pathlib import Path

from PySide6.QtGui import QFontDatabase, QImage

from .i18n import N_, dname, tr
from .modules import Module, fill, get_path, legacy_modules, load_modules, set_path

APP_DIR = Path(__file__).resolve().parent.parent      # .../app
ROOT = APP_DIR.parent                                  # dossier du bundle
CARD_EXT = ".wqcard"
SCHEMA_VERSION = 2
IMG_EXTS = (".png", ".webp", ".jpg", ".jpeg", ".bmp")

# clés « de style » d'une carte, rangées par catégorie (pour « Appliquer le style »)
CATEGORIES = [
    ("fond", N_("Fond et décors")),
    ("couleurs", N_("Couleurs et dégradés")),
    ("polices", N_("Polices")),
    ("tailles", N_("Tailles de texte")),
    ("placement", N_("Placement des éléments")),
    ("textes", N_("Textes du haut / du bas par défaut")),
]
STRUCT_KEYS = ("haut", "titre", "flux", "pastille", "restriction", "bas", "regles")
STRUCT_LABELS = {"haut": N_("Texte du haut"), "titre": N_("Titre"), "flux": N_("Ambiance + Règles"),
                 "pastille": N_("Pastille d'or"), "restriction": N_("Restriction de classe"), "bas": N_("Texte du bas"),
                 "regles": N_("Règles")}


MONSTER_STATS = ("pv", "mouvement", "combat", "tir", "force", "endurance", "initiative", "attaques", "armure", "dommages")


def read_json(path: Path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path: Path, obj) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def slugify(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").lower()
    return s or "sans_nom"


# --------------------------------------------------------------------------- outils d'arbre
def is_leaf(v) -> bool:
    """Feuille = tout sauf un dict « structurel ». Une peinture/un fond (dict avec 'type') est une feuille."""
    return not isinstance(v, dict) or "type" in v


def deep_merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and not is_leaf(v) and isinstance(out.get(k), dict) and not is_leaf(out[k]):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def flatten(d: dict, prefix=()) -> dict:
    out = {}
    for k, v in d.items():
        if is_leaf(v):
            out[prefix + (k,)] = v
        else:
            out.update(flatten(v, prefix + (k,)))
    return out


def _set_path(d: dict, path: tuple, value, delete=False):
    for k in path[:-1]:
        d = d.setdefault(k, {})
    if delete:
        d.pop(path[-1], None)
    else:
        d[path[-1]] = copy.deepcopy(value)


def category_of(path: tuple) -> str:
    if path[0] == "textes_defaut":
        return "textes"
    if path[0] == "actifs":
        return "fond"
    sub = path[1] if len(path) > 1 else ""
    if sub in ("fond", "bordures", "pastille_image", "restriction_image", "restriction_opacite"):
        return "fond"
    if sub in ("couleurs", "polices", "tailles", "placement"):
        return sub
    return "fond"


PATH_LABELS = {
    "fond": N_("Fond"), "bordures": N_("Bordures"), "pastille_image": N_("Image de la pastille"),
    "restriction_image": N_("Image de la restriction"), "restriction_opacite": N_("Opacité de la restriction"),
    "pastille": N_("Pastille"), "restriction": N_("Restriction"),
    "haut": N_("Texte du haut"), "titre": N_("Titre"), "bas": N_("Texte du bas"), "lore": N_("Ambiance"),
    "regles": N_("Règles"), "flux": N_("Ambiance + Règles"), "degrade_bas": N_("Dégradé d'arrière-plan inférieur"),
    "stats": N_("Tableau de stats"), "actif": N_("Actif"), "peinture": N_("Dégradé"),
}


def path_label(path: tuple) -> str:
    parts = [p for p in path if p not in ("apparence",)]
    return " › ".join(tr(PATH_LABELS.get(p, p)) for p in parts)


def clone_peinture(p):
    return copy.deepcopy(p)


class Data:
    """Accès centralisé aux ressources (DATA + USERDATA)."""

    SUBDIRS = ("POLICES", "FONDS", "MEDAILLONS", "ILLUSTRATIONS", "TYPES", "STYLES",
               "DEGRADES", "CLASSES", "MENTIONS", "LANG", "REGLES", "MODULES")
    USER_EXTRA = ("PROJETS", "EXPORTS")

    def __init__(self, root=None, user=None):
        self.root = Path(root or os.environ.get("WQ_DATA") or (ROOT / "DATA"))
        self.user = Path(user or os.environ.get("WQ_USERDATA") or (ROOT / "USERDATA"))
        for base in (self.root, self.user):
            for sub in self.SUBDIRS:
                (base / sub).mkdir(parents=True, exist_ok=True)
        for sub in self.USER_EXTRA:
            (self.user / sub).mkdir(parents=True, exist_ok=True)
        (self.root / "EXEMPLES").mkdir(parents=True, exist_ok=True)
        self._migrate_cartes()
        self.project: Path | None = self._initial_project()   # None = espace de travail vide
        self._fonts_loaded: set[str] = set()
        self._font_src: dict[str, str] = {}
        self._images: dict[tuple, QImage] = {}
        self.types: dict[str, dict] = {}
        self.modules: dict[str, Module] = {}
        self._spec_cache: dict[str, dict] = {}
        self.styles: dict[str, dict] = {}
        self.degrades: dict[str, dict] = {}
        self.classes: list[dict] = []
        self.mention_cats: list[dict] = []
        self.errors: list[str] = []
        self.reload()

    # ------------------------------------------------------------------ chargement
    def reload(self) -> None:
        self.errors = []
        self._images.clear()
        self._load_fonts()
        self.modules = load_modules(self.root, self.user, self.errors)
        self.types = self._load_dir("TYPES", "Type")
        self._spec_cache = {}
        for t in self.types.values():                      # anciens types (sans « modules ») : convertis à la volée
            if not t.get("modules"):
                t["modules"] = legacy_modules(t)
        self.styles = self._load_dir("STYLES", "Style")
        self.degrades = self._load_dir("DEGRADES", "Dégradé")
        self._load_classes()
        self._load_mentions()

    def _load_fonts(self) -> None:
        for base, tag in ((self.root, "fournie"), (self.user, "perso")):
            for p in sorted((base / "POLICES").rglob("*")):
                if p.suffix.lower() in (".ttf", ".otf") and str(p) not in self._fonts_loaded:
                    fid = QFontDatabase.addApplicationFont(str(p))
                    if fid < 0:
                        self.errors.append(f"Police illisible : {p.name}")
                    else:
                        for fam in QFontDatabase.applicationFontFamilies(fid):
                            self._font_src.setdefault(fam, tag)
                    self._fonts_loaded.add(str(p))

    def font_list(self) -> list[dict]:
        """[{famille, source}] : polices du dossier d'abord, puis celles du système."""
        out = [{"famille": f, "source": s} for f, s in sorted(self._font_src.items(), key=lambda kv: (kv[1] != "fournie", kv[0].lower()))]
        have = set(self._font_src)
        for f in QFontDatabase.families():
            if f not in have:
                out.append({"famille": f, "source": "système"})
        return out

    def _load_dir(self, sub: str, label: str) -> dict:
        res: dict[str, dict] = {}
        for base, origin in ((self.root, "DATA"), (self.user, "USERDATA")):
            for p in sorted((base / sub).glob("*.json")):
                try:
                    obj = read_json(p)
                    obj.setdefault("id", p.stem)
                    obj["_origine"] = origin
                    obj["_fichier"] = str(p)
                    res[obj["id"]] = obj
                except Exception as exc:
                    self.errors.append(f"{label} invalide {p.name} : {exc}")
        key = lambda kv: (kv[1].get("ordre", 999), kv[1].get("groupe", ""), kv[1].get("nom", ""))
        return dict(sorted(res.items(), key=key))

    def _load_classes(self) -> None:
        byid: dict[str, dict] = {}
        for base in (self.root, self.user):
            for p in sorted((base / "CLASSES").glob("*.json")):
                try:
                    for c in read_json(p).get("classes", []):
                        byid[c["id"]] = c
                except Exception as exc:
                    self.errors.append(f"Classes invalides {p.name} : {exc}")
        self.classes = sorted(byid.values(), key=lambda c: c.get("ordre", 99))

    def _load_mentions(self) -> None:
        cats: dict[str, dict] = {}
        for base, origin in ((self.root, "DATA"), (self.user, "USERDATA")):
            for p in sorted((base / "MENTIONS").glob("*.json")):
                try:
                    obj = read_json(p)
                    cid = p.stem
                    cat = cats.setdefault(cid, {"id": cid, "nom": obj.get("nom", cid), "ordre": obj.get("ordre", 99),
                                                "mentions": [], "genere": obj.get("genere"), "perso": [], "noms": obj.get("noms")})
                    cat["nom"] = obj.get("nom", cat["nom"])
                    if obj.get("genere"):
                        cat["genere"] = obj["genere"]
                    for m in obj.get("mentions", []):
                        if m not in cat["mentions"]:
                            cat["mentions"].append(m)
                            if origin == "USERDATA":
                                cat["perso"].append(m)
                except Exception as exc:
                    self.errors.append(f"Mentions invalides {p.name} : {exc}")
        for cat in cats.values():
            if cat.get("genere") == "classes":
                for c in self.classes:
                    m = c["nom"].upper()
                    if m not in cat["mentions"]:
                        cat["mentions"].append(m)
        self.mention_cats = sorted(cats.values(), key=lambda c: (c["ordre"], c["nom"]))

    # ------------------------------------------------------------------ fichiers
    def abspath(self, rel) -> Path | None:
        if not rel:
            return None
        p = Path(rel)
        if p.is_absolute():
            return p
        for base in (self.user, self.root):
            if (base / p).exists():
                return base / p
        return self.root / p

    def image(self, rel) -> QImage | None:
        p = self.abspath(rel)
        if p is None or not p.exists():
            return None
        key = (str(p), p.stat().st_mtime_ns)
        img = self._images.get(key)
        if img is None:
            img = QImage(str(p))
            if img.isNull():
                return None
            img = img.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            self._images[key] = img
        return img

    def list_files(self, sub: str, exts=IMG_EXTS) -> list[str]:
        """Chemins relatifs (SUB/dossier/fichier.png) de DATA et USERDATA, sans doublons."""
        seen, out = set(), []
        for base in (self.user, self.root):
            b = base / sub
            for p in sorted(b.rglob("*")):
                if p.is_file() and p.suffix.lower() in exts and not any(x.startswith(".") for x in p.relative_to(b).parts):
                    rel = f"{sub}/{p.relative_to(b).as_posix()}"
                    if rel not in seen:
                        seen.add(rel)
                        out.append(rel)
        return out

    def origin_of(self, rel: str) -> str:
        p = self.abspath(rel)
        try:
            p.resolve().relative_to(self.user.resolve())
            return "USERDATA"
        except Exception:
            return "DATA"

    def import_image(self, src, sub="ILLUSTRATIONS", dossier="") -> str:
        """Copie une image dans USERDATA/<sub>/<dossier> et renvoie son chemin relatif."""
        src = Path(src)
        dest_dir = self.user / sub / dossier if dossier else self.user / sub
        dest_dir.mkdir(parents=True, exist_ok=True)
        for base in (self.user, self.root):
            try:
                rel = src.resolve().relative_to((base / sub).resolve())
                return f"{sub}/{rel.as_posix()}"
            except ValueError:
                pass
        dest = dest_dir / src.name
        n = 1
        while dest.exists() and dest.read_bytes() != src.read_bytes():
            dest = dest_dir / f"{src.stem}_{n}{src.suffix}"
            n += 1
        if not dest.exists():
            dest.write_bytes(src.read_bytes())
        return f"{sub}/{dest.relative_to(self.user / sub).as_posix()}"

    def import_qimage(self, img: QImage, name="collage", sub="ILLUSTRATIONS", dossier="") -> str:
        dest_dir = self.user / sub / dossier if dossier else self.user / sub
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{name}_{time.strftime('%Y%m%d_%H%M%S')}.png"
        img.save(str(dest), "PNG")
        return f"{sub}/{dest.relative_to(self.user / sub).as_posix()}"

    # ------------------------------------------------------------------ fiches de monstre
    def jets_pour_toucher(self) -> dict[int, list[str]]:
        """{niveau de Combat 1..10: [jet à obtenir contre un adversaire de Combat 1..10]} (USERDATA/REGLES remplace DATA/REGLES)."""
        out: dict[int, list[str]] = {}
        for base in (self.root, self.user):
            f = base / "REGLES" / "jets_pour_toucher.json"
            if f.exists():
                try:
                    for k, v in read_json(f).get("niveaux", {}).items():
                        out[int(k)] = [str(x) for x in v]
                except Exception as exc:
                    self.errors.append(f"Jets pour toucher invalides : {exc}")
        return out

    def toucher_de(self, combat) -> list[str]:
        """Les 10 jets pour toucher d'un monstre selon son Combat (liste de 10 vides si le Combat n'est pas 1..10)."""
        m = re.match(r"\s*(\d+)", str(combat or ""))
        row = self.jets_pour_toucher().get(int(m.group(1))) if m else None
        row = list(row or [])[:10]
        return row + [""] * (10 - len(row))

    def new_monsters(self) -> list[dict]:
        return [self.new_monster()]

    @staticmethod
    def new_monster() -> dict:
        return {"nom": "", "stats": {k: "" for k in MONSTER_STATS}, "or": "", "toucher_auto": True, "toucher": [""] * 10}

    def monster_toucher(self, m: dict) -> list[str]:
        if m.get("toucher_auto", True):
            return self.toucher_de((m.get("stats") or {}).get("combat"))
        row = [str(x) for x in (m.get("toucher") or [])][:10]
        return row + [""] * (10 - len(row))

    # ------------------------------------------------------------------ dégradés
    def peinture_degrade(self, did: str) -> dict | None:
        d = self.degrades.get(did)
        if not d:
            return None
        return {"type": "degrade", "nom": d.get("nom", did), "stops": copy.deepcopy(d["stops"])}

    def save_degrade(self, peinture: dict, nom: str) -> str:
        did = slugify(nom)
        obj = {"id": did, "nom": nom, "ordre": 500, "stops": copy.deepcopy(peinture["stops"])}
        write_json(self.user / "DEGRADES" / f"{did}.json", obj)
        self.degrades = self._load_dir("DEGRADES", "Dégradé")
        return did

    def delete_user_file(self, kind: str, did: str) -> None:
        f = self.user / kind / f"{did}.json"
        if f.exists():
            f.unlink()
        self.reload()

    # ------------------------------------------------------------------ mentions
    def save_mention(self, cat_id: str, texte: str) -> None:
        f = self.user / "MENTIONS" / f"{cat_id}.json"
        obj = read_json(f) if f.exists() else {"nom": next((c["nom"] for c in self.mention_cats if c["id"] == cat_id), cat_id),
                                               "ordre": next((c["ordre"] for c in self.mention_cats if c["id"] == cat_id), 99),
                                               "mentions": []}
        if texte not in obj["mentions"]:
            obj["mentions"].append(texte)
        write_json(f, obj)
        self._load_mentions()

    def new_mention_cat(self, nom: str) -> str:
        cid = slugify(nom)
        f = self.user / "MENTIONS" / f"{cid}.json"
        if not f.exists():
            write_json(f, {"nom": nom, "ordre": 90, "mentions": []})
        self._load_mentions()
        return cid

    # ------------------------------------------------------------------ restriction de classe
    def restriction_text(self, card: dict) -> str:
        r = card.get("restriction", {})
        if r.get("mode") == "libre":
            return r.get("libre", "")
        order = {c["id"]: c for c in self.classes}
        sel = [order[i] for i in sorted(r.get("classes", []), key=lambda i: order.get(i, {}).get("ordre", 99)) if i in order]
        if not sel:
            return ""
        suffix = r.get("suffixe", " Uniquement")
        if r.get("affichage", "initiales") == "noms":
            return ", ".join(c["nom"] for c in sel) + suffix
        return "-".join(c["initiale"] for c in sel) + suffix

    # ------------------------------------------------------------------ styles & cartes
    def type_of(self, type_id: str | None) -> dict:
        if type_id in self.types:
            return self.types[type_id]
        return next(iter(self.types.values()), {})

    # --- éléments d'un modèle : « oui » (toujours), « option » (case à cocher), « non » (absent partout)
    def element_specs(self, type_id: str | None) -> dict[str, dict]:
        """Éléments déclarés par les modules du type : {clé: {defaut, actif, actif_defaut, instance}}."""
        t = self.type_of(type_id)
        key = t.get("id", "")
        if key not in self._spec_cache:
            out: dict[str, dict] = {}
            for inst in t.get("modules", []):
                mod = self.modules.get(inst["module"])
                if mod:
                    for k, sp in mod.elements(inst).items():
                        out[k] = {**sp, "instance": inst["id"]}
            self._spec_cache[key] = out
        return self._spec_cache[key]

    def instances(self, type_id: str | None) -> list[dict]:
        return self.type_of(type_id).get("modules", [])

    def instance(self, type_id: str | None, inst_id: str) -> dict | None:
        return next((i for i in self.instances(type_id) if i["id"] == inst_id), None)

    def params_of(self, type_id: str | None, inst_id: str) -> dict:
        """Paramètres effectifs d'une instance (défauts du module + valeurs du modèle)."""
        inst = self.instance(type_id, inst_id)
        if not inst:
            return {}
        mod = self.modules.get(inst["module"])
        return {**((mod.m.get("parametres") if mod else None) or {}), **(inst.get("params") or {})}

    def elements(self, card: dict) -> dict[str, str]:
        """États des éléments de la carte : défauts des modules < type < style d'origine (s'il existe encore)."""
        t = self.type_of(card.get("type"))
        out = {k: sp["defaut"] for k, sp in self.element_specs(card.get("type")).items()}
        out.update(t.get("elements") or {})
        st = self.styles.get((card.get("style_origine") or {}).get("id"))
        if st and st.get("type") == t.get("id"):
            out.update(st.get("elements") or {})
        return {k: (v if v in ("oui", "option", "non") else "option") for k, v in out.items()}

    def el_on(self, card: dict, key: str) -> bool:
        """L'élément est-il visible sur cette carte ? (« option » : selon la case cochée dans la carte)."""
        state = self.elements(card).get(key, "non")
        if state != "option":
            return state == "oui"
        sp = self.element_specs(card.get("type")).get(key) or {}
        if not sp.get("actif"):
            return True
        return bool(get_path(card, sp["actif"], sp.get("actif_defaut", True)))

    def calques(self, type_id: str | None) -> dict[str, dict]:
        """Éléments de structure déplaçables (instances dont le module déclare « calque ») : {id: spec}."""
        out = {}
        insts = self.instances(type_id)
        order = sorted(range(len(insts)), key=lambda i: (insts[i].get("ordre", 100 + i), i))
        for inst in (insts[i] for i in order):
            mod = self.modules.get(inst["module"])
            cal = mod.m.get("calque") if mod else None
            if not cal:
                continue
            out[inst["id"]] = {
                "zone": fill(cal.get("zone", "apparence.placement.{id}"), inst["id"]),
                "nom": cal.get("nom") or inst.get("nom") or mod.nom,
                "point": bool(cal.get("point") or cal.get("image")),
                "image": cal.get("image"),
                "redimensionnable": cal.get("redimensionnable", True),
            }
        return out

    def calque_visible(self, card: dict, inst_id: str) -> bool:
        keys = [k for k, sp in self.element_specs(card.get("type")).items() if sp.get("instance") == inst_id]
        return any(self.el_on(card, k) for k in keys) if keys else True

    def actif_keys(self, type_id: str | None) -> dict[str, bool]:
        """Éléments « option » mémorisés dans card["actifs"] : {clé: valeur par défaut}."""
        return {k: bool(sp.get("actif_defaut", False)) for k, sp in self.element_specs(type_id).items()
                if str(sp.get("actif", "")).startswith("actifs.")}

    def resolve_style(self, style_id: str, type_id: str | None = None) -> dict:
        """« Managed » complet d'un style : {apparence, actifs, textes_defaut} (défauts du type + surcharges du style)."""
        st = self.styles.get(style_id, {})
        t = self.type_of(type_id or st.get("type"))
        app = deep_merge(t.get("apparence_defaut", {}), st.get("apparence", {}))
        return {
            "apparence": app,
            "actifs": deep_merge(self.actif_keys(type_id or st.get("type")), st.get("actifs", {})),
            "textes_defaut": deep_merge({"haut": "", "bas": ""}, st.get("textes_defaut", {})),
        }

    def managed_of(self, card: dict) -> dict:
        return {
            "apparence": card["apparence"],
            "actifs": {k: bool(card.get("actifs", {}).get(k, False)) for k in self.actif_keys(card.get("type"))},
            "textes_defaut": {"haut": card["textes"].get("haut", ""), "bas": card["textes"].get("bas", "")},
        }

    def new_card(self, style_id: str | None = None) -> dict:
        if style_id not in self.styles:
            style_id = next(iter(self.styles), None)
        st = self.styles.get(style_id, {})
        type_id = st.get("type") or next(iter(self.types), None)
        m = self.resolve_style(style_id, type_id)
        t = self.type_of(type_id)
        card = {
            "version": SCHEMA_VERSION,
            "type": type_id,
            "style_origine": {"id": style_id, "nom": st.get("nom", style_id), "snapshot": copy.deepcopy(m)},
            "apparence": copy.deepcopy(m["apparence"]),
            "textes": {"haut": m["textes_defaut"]["haut"], "bas": m["textes_defaut"]["bas"]},
            "actifs": dict(m["actifs"]),
            "objets": [],
            "verrous": {k: True for k in STRUCT_KEYS},
        }
        for inst in t.get("modules", []):               # valeurs par défaut des champs déclarés par les modules
            mod = self.modules.get(inst["module"])
            if not mod:
                continue
            if mod.m.get("calque"):
                card["verrous"][inst["id"]] = True
            for ch in mod.champs():
                path = fill(ch.get("lie", "donnees.{id}." + ch["cle"]), inst["id"])
                if get_path(card, path) is not None or "defaut" not in ch and ch["cle"] not in (inst.get("defauts") or {}):
                    continue
                val = (inst.get("defauts") or {}).get(ch["cle"], ch.get("defaut"))
                set_path(card, path, self.new_monsters() if val == "$monstres" else copy.deepcopy(val))
        return card

    # --- appliquer un style
    def style_diff(self, card: dict, style_id: str) -> dict[str, list[tuple]]:
        """Pour chaque catégorie : chemins que l'utilisateur a modifiés par rapport au style d'origine (snapshot)."""
        snap = flatten((card.get("style_origine") or {}).get("snapshot", {}))
        cur = flatten(self.managed_of(card))
        out: dict[str, list] = {c: [] for c, _ in CATEGORIES}
        for path, val in cur.items():
            if path in snap and snap[path] != val:
                out[category_of(path)].append(path)
        return out

    def style_changes(self, card: dict, style_id: str) -> dict[str, int]:
        """Nombre d'éléments qui changeraient si on appliquait le style tel quel (info pour la boîte de dialogue)."""
        new = flatten(self.resolve_style(style_id, card.get("type")))
        cur = flatten(self.managed_of(card))
        out = {c: 0 for c, _ in CATEGORIES}
        for path in set(new) | set(cur):
            if new.get(path) != cur.get(path):
                out[category_of(path)] += 1
        return out

    def convert_card(self, card: dict, style_id: str, cats: set[str] | None = None, reset: bool = False) -> dict:
        """Change le type de la carte (en place) : repart d'une carte neuve du style choisi et reporte les contenus
        qui existent dans le nouveau type (textes de même nom, objets libres, données des modules communs).
        Réglages d'apparence : catégorie décochée = on garde ceux de la carte (pour les éléments qui existent dans le
        nouveau type) ; cochée = ceux du style, sauf vos éléments modifiés si reset=False."""
        cats = set(c for c, _ in CATEGORIES) if cats is None else cats
        old = copy.deepcopy(card)
        diffs = self.style_diff(old, (old.get("style_origine") or {}).get("id"))
        new = self.new_card(style_id)

        def elem(path):          # (apparence, couleurs, titre, …) -> (apparence, couleurs, titre)
            return path[:3] if len(path) > 2 and path[1] in ("couleurs", "polices", "tailles", "placement") else path[:2]

        keep = set()
        for cid, _ in CATEGORIES:
            if cid == "textes":
                continue
            if cid not in cats:
                for path in flatten(self.managed_of(old)):
                    if category_of(path) == cid:
                        keep.add(elem(path))
            elif not reset:
                keep.update(elem(pth) for pth in diffs.get(cid, []))
        for e in keep:
            src, dst = old, new
            for k in e[:-1]:
                src = src.get(k) if isinstance(src, dict) else None
                dst = dst.get(k) if isinstance(dst, dict) else None
            if isinstance(src, dict) and isinstance(dst, dict) and e[-1] in src and e[-1] in dst:
                dst[e[-1]] = src[e[-1]]
        new["objets"] = old.get("objets", [])
        if not reset:                      # « tout réinitialiser » repart aussi des textes et données du nouveau style
            for k, v in (old.get("textes") or {}).items():
                if v and k in new["textes"]:
                    new["textes"][k] = v
            for k, v in (old.get("donnees") or {}).items():
                if k in (new.get("donnees") or {}):
                    new["donnees"][k] = v
            for k in ("restriction", "monstres", "niveau"):
                if k in old and k in new:
                    new[k] = old[k]
        card.clear()
        card.update(new)
        return card

    def apply_style(self, card: dict, style_id: str, cats: set[str], reset: bool) -> dict:
        """COPIE les réglages du style dans la carte. reset=False : textes, illustrations et objets ne sont jamais touchés et
        les éléments modifiés sont conservés ; reset=True : tout est réinitialisé, textes et données compris (objets libres conservés)."""
        st = self.styles[style_id]
        new_m = self.resolve_style(style_id, card.get("type"))
        new = flatten(new_m)
        snap_tree = (card.get("style_origine") or {}).get("snapshot") or {}
        snap = flatten(snap_tree)
        cur_m = self.managed_of(card)
        cur = flatten(cur_m)
        result = {"apparence": copy.deepcopy(card["apparence"]), "actifs": dict(card["actifs"]),
                  "textes_defaut": {"haut": card["textes"].get("haut", ""), "bas": card["textes"].get("bas", "")}}
        new_snap = copy.deepcopy(snap_tree) if snap_tree else {"apparence": {}, "actifs": {}, "textes_defaut": {}}
        for path in set(new) | set(cur) | set(snap):
            cat = category_of(path)
            if cat not in cats:
                continue
            modified = path in cur and path in snap and cur[path] != snap[path]
            if path in new:
                _set_path(new_snap, path, new[path])
            else:
                _set_path(new_snap, path, None, delete=True)
            if modified and not reset:
                continue
            if path in new:
                _set_path(result, path, new[path])
            else:
                _set_path(result, path, None, delete=True)
        card["apparence"] = result["apparence"]
        card["actifs"].update(result["actifs"])
        for k in ("haut", "bas"):
            if self.instance(card.get("type"), k):
                card["textes"][k] = result["textes_defaut"][k]
        card["style_origine"] = {"id": style_id, "nom": st.get("nom", style_id), "snapshot": new_snap}
        if reset:                          # « tout réinitialiser » : textes et données repartent aussi du style (objets libres conservés)
            fresh = self.new_card(style_id)
            for k in ("textes", "restriction", "donnees", "monstres", "niveau"):
                if k in fresh:
                    card[k] = fresh[k]
        return card

    def save_style(self, card: dict, nom: str, groupe: str = "Mes styles") -> str:
        """Enregistre l'apparence de la carte comme style (USERDATA/STYLES)."""
        sid = slugify(nom)
        m = self.managed_of(card)
        obj = {"id": sid, "nom": nom, "groupe": groupe, "ordre": 500, "type": card.get("type"),
               "apparence": copy.deepcopy(m["apparence"]), "actifs": m["actifs"], "textes_defaut": m["textes_defaut"]}
        write_json(self.user / "STYLES" / f"{sid}.json", obj)
        self.styles = self._load_dir("STYLES", "Style")
        card["style_origine"] = {"id": sid, "nom": nom, "snapshot": copy.deepcopy(self.resolve_style(sid, card.get("type")))}
        return sid

    # ------------------------------------------------------------------ objets
    @staticmethod
    def new_object_id(card: dict) -> str:
        used = {o.get("id") for o in card.get("objets", [])}
        n = 1
        while f"o{n}" in used:
            n += 1
        return f"o{n}"

    def make_image_object(self, card: dict, fichier: str, W=768, H=1152) -> dict:
        img = self.image(fichier)
        s = 1.0
        if img is not None:
            s = min(1.0, 560 / max(1, img.width()), 560 / max(1, img.height()))
        return {"id": self.new_object_id(card), "kind": "image", "nom": Path(fichier).stem, "fichier": fichier,
                "x": W / 2, "y": H / 2 - 60, "echelle": round(s, 4), "rot": 0, "contour": True, "marge": 16,
                "dessus": False, "visible": True, "verrou": False}

    def make_text_object(self, card: dict, W=768, H=1152) -> dict:
        return {"id": self.new_object_id(card), "kind": "texte", "nom": "Encart de texte", "markup": "Texte",
                "x": W / 2, "y": H / 2, "l": 300, "h": 120, "rot": 0, "police": "Garamond", "taille": None,
                "gras": False, "italique": False, "align": "center",
                "couleur": {"type": "couleur", "couleur": "#000000"},
                "cadre": {"actif": False, "couleur": "#000000", "epaisseur": 3, "fond": None, "rayon": 0},
                "contour": False, "marge": 12, "dessus": True, "visible": True, "verrou": False}

    # ------------------------------------------------------------------ cartes (fichiers)
    # ------------------------------------------------------------------ projets (un projet = un deck)
    DECK_DEFAULT = {"ordre": [], "grille": {"lignes": 7, "colonnes": 10, "fond": "#000000", "limite_tts": True}}

    def _migrate_cartes(self):
        """V2 initiale : USERDATA/CARTES -> projet « Mes cartes »."""
        old = self.user / "CARTES"
        if old.is_dir() and any(old.glob(f"*{CARD_EXT}")):
            dest = self.user / "PROJETS" / "mes_cartes"
            if not dest.exists():
                old.rename(dest)
                write_json(dest / "deck.json", {"nom": "Mes cartes", **copy.deepcopy(self.DECK_DEFAULT)})
        if old.is_dir() and not any(old.iterdir()):
            old.rmdir()

    def config(self) -> dict:
        f = self.user / "config.json"
        try:
            return read_json(f) if f.exists() else {}
        except Exception:
            return {}

    def set_config(self, key: str, value) -> None:
        cfg = self.config()
        cfg[key] = value
        write_json(self.user / "config.json", cfg)

    def _initial_project(self) -> Path | None:
        base = self.user / "PROJETS"
        want = self.config().get("projet")
        if want and (base / want).is_dir():
            return base / want
        return None

    def projects(self) -> list[tuple[str, str]]:
        """[(slug, nom)]"""
        out = []
        for p in sorted((self.user / "PROJETS").iterdir()):
            if p.is_dir():
                try:
                    nom = dname(read_json(p / "deck.json"), "nom") if (p / "deck.json").exists() else p.name
                except Exception:
                    nom = p.name
                out.append((p.name, nom))
        return out

    def examples(self) -> list[tuple[str, str]]:
        """[(slug, nom)] des decks exemples livrés dans DATA/EXEMPLES."""
        out = []
        for p in sorted((self.root / "EXEMPLES").glob("*")):
            if p.is_dir() and (p / "deck.json").exists():
                try:
                    out.append((p.name, dname(read_json(p / "deck.json"), "nom")))
                except Exception:
                    out.append((p.name, p.name))
        return out

    def install_example(self, slug: str) -> str:
        """Copie le deck exemple dans USERDATA/PROJETS (l'original reste intact). Retourne le slug du projet."""
        import shutil
        src = self.root / "EXEMPLES" / slug
        dest = self.user / "PROJETS" / slug
        if not dest.exists():
            shutil.copytree(src, dest)
        return dest.name

    def create_project(self, nom: str) -> Path:
        base = self.user / "PROJETS"
        slug = slugify(nom)
        p, n = base / slug, 2
        while p.exists():
            p = base / f"{slug}_{n}"
            n += 1
        p.mkdir(parents=True)
        write_json(p / "deck.json", {"nom": nom, **copy.deepcopy(self.DECK_DEFAULT)})
        return p

    def open_project(self, slug: str) -> None:
        self.project = self.user / "PROJETS" / slug
        cfg = self.config()
        cfg["projet"] = slug
        write_json(self.user / "config.json", cfg)

    def deck(self) -> dict:
        if self.project is None:
            return {"nom": "", **copy.deepcopy(self.DECK_DEFAULT)}
        f = self.project / "deck.json"
        d = {"nom": self.project.name}
        try:
            if f.exists():
                d.update(read_json(f))
        except Exception:
            pass
        d = deep_merge({"nom": d["nom"], **copy.deepcopy(self.DECK_DEFAULT)}, d)
        d["ordre"] = d.get("ordre", [])
        return d

    def save_deck(self, deck: dict) -> None:
        if self.project is None:
            return
        write_json(self.project / "deck.json", deck)

    def rename_project(self, nom: str) -> None:
        d = self.deck()
        d["nom"] = nom
        self.save_deck(d)

    def card_files(self) -> list[Path]:
        """Cartes du projet, dans l'ordre du deck (les nouvelles à la fin)."""
        if self.project is None:
            return []
        files = {p.name: p for p in self.project.glob(f"*{CARD_EXT}")}
        order = [n for n in self.deck()["ordre"] if n in files]
        rest = sorted((n for n in files if n not in order), key=lambda n: files[n].stat().st_mtime)
        return [files[n] for n in order + rest]

    def set_order(self, names: list[str]) -> None:
        d = self.deck()
        d["ordre"] = names
        self.save_deck(d)

    def load_card(self, path: Path) -> dict:
        card = read_json(path)
        if card.get("version", 1) < 2:
            card = self.migrate_v1(card)
        base = self.new_card((card.get("style_origine") or {}).get("id"))
        for k in ("textes", "actifs", "verrous"):
            for kk, vv in base[k].items():
                card.setdefault(k, {}).setdefault(kk, vv)
        for k, v in base.items():                       # champs propres aux modules (restriction, monstres, niveau…)
            if k not in ("version", "type", "style_origine", "apparence", "textes", "actifs", "verrous", "objets"):
                card.setdefault(k, v)
        card.setdefault("objets", [])
        card.setdefault("type", base["type"])
        card.setdefault("style_origine", base["style_origine"])
        card["apparence"] = deep_merge(base["apparence"], card.get("apparence", {}))
        return card

    def save_card(self, card: dict, path: Path) -> None:
        write_json(path, card)

    # ------------------------------------------------------------------ migration V1 -> V2
    def migrate_v1(self, old: dict) -> dict:
        sid = old.get("type") if old.get("type") in self.styles else next(iter(self.styles), None)
        card = self.new_card(sid)
        tx = old.get("textes", {})
        for k in ("haut", "titre", "lore", "regles", "pastille", "bas"):
            if k in tx:
                card["textes"][k] = tx[k]
        act = old.get("actifs", {})
        if "pastille" in act:
            card["actifs"]["pastille"] = bool(act["pastille"])
        info = (tx.get("info") or "").strip()
        if "info" in act:
            card["actifs"]["restriction"] = bool(act["info"])
        m = re.fullmatch(r"([A-Za-z](?:-[A-Za-z])*)\s+uniquement", info, re.I)
        known = {c["initiale"].upper(): c["id"] for c in self.classes}
        if m and all(x.upper() in known for x in m.group(1).split("-")):
            card["restriction"].update({"mode": "classes", "classes": [known[x.upper()] for x in m.group(1).split("-")]})
        elif info:
            card["restriction"].update({"mode": "libre", "libre": info})
        ill = old.get("illustration")
        if ill and ill.get("fichier"):
            o = self.make_image_object(card, ill["fichier"])
            o.update({"x": ill.get("x", 384), "y": ill.get("y", 576), "echelle": ill.get("echelle", 1.0),
                      "contour": ill.get("contour", True)})
            if ill.get("marge") is not None:
                o["marge"] = ill["marge"]
            card["objets"].append(o)
        sz = old.get("tailles", {})
        tl = card["apparence"]["tailles"]
        for k in ("titre", "bas"):
            if sz.get(k):
                tl[k] = sz[k]
        if sz.get("flux"):
            tl["lore"] = tl["regles"] = sz["flux"]
        return card
