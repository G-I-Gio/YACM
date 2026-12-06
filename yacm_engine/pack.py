"""Un pack = un dossier qui décrit un jeu (voir SPEC_V4_WORKFLOW.md, section 7).

    PACKS/<id>/pack.json        nom, description, version, format, defauts, ressources
    PACKS/<id>/types/*.json     un graphe de nœuds par type de carte
    PACKS/<id>/tables/*.json    données du jeu (classes, jets…), lues par les nœuds du pack
    PACKS/<id>/noeuds/<id>/     nœuds propres au pack (noeud.json + rendu.py)
    PACKS/<id>/images/ polices/

`user` (facultatif) est un dossier de même structure dont les fichiers ont priorité (images importées, polices perso).
"""
from __future__ import annotations

import copy, json, time
from pathlib import Path

from PySide6.QtGui import QFontDatabase, QImage

from . import collections_pack, couleurs_nommees, draw, entrees_palette
from .collections_pack import CollectionsMixin
from .heritage import deep_merge, resoudre_styles
from .langues import LanguesPack
from .i18n import tr
from .nodes import BUILTIN, load_nodes

FORMAT_NEUTRE = (800, 800)           # format de secours, uniquement pour ne pas planter : un pack sans `format` valide est signalé comme erreur

API_VERSION = 1
IMG_EXTS = (".png", ".webp", ".jpg", ".jpeg", ".bmp")
_loaded_fonts: dict[str, list[str]] = {}


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class Pack(LanguesPack, CollectionsMixin):
    def __init__(self, folder, user=None, allow_code: bool = True):
        self.allow_code = allow_code          # False : les scripts Python de ce pack ne sont jamais exécutés (voir nodes.CodeNotAllowed)
        self.dir = Path(folder)
        self.user = Path(user) if user else None
        self.layers: list[Path] = []         # ressources propres à un fichier ouvert / à un projet (images/, polices/, degrades/), la plus prioritaire d'abord
        self.errors: list[str] = []
        self.manifest: dict = {}
        self.types: dict[str, dict] = {}
        self.abstraits: set[str] = set()
        self.types_perso: dict[str, dict] = {}            # types personnels (dossier de l'utilisateur) : fiche, état, raisons ; voir types_perso.py
        self.dirs_perso: list[Path] = []                  # dossiers de ces types : leurs images et polices sont des ressources du pack
        self.types_indisponibles: dict[str, dict] = {}    # ceux qui ne peuvent pas servir ici (leurs cartes retombent sur le type d'origine)
        self.edition: set[str] = set()                    # types ouverts dans l'éditeur de type : tout y est modifiable, même ce que le type déclare « définitif »
        self.styles: dict[str, dict] = {}
        self.degrades: dict[str, dict] = {}
        self.couleurs_nommees: dict[str, dict] = {}     # couleurs unies nommées (pack, utilisateur), même principe que les dégradés
        self.tables: dict[str, dict] = {}
        self._init_collections()                          # listes de choix partagées (collections_pack.py)
        self.nodes: dict = {}
        self._images: dict[tuple, QImage] = {}
        self._derives: dict = {}
        self._paths: dict[str, tuple] = {}       # rel -> (heure, chemin trouvé)
        self._stat: dict[str, tuple] = {}        # chemin -> (heure du contrôle, mtime)
        self.reload()

    # ------------------------------------------------------------------ chargement
    def set_layers(self, folders) -> None:
        """Couches de ressources du fichier / projet ouvert (la plus prioritaire d'abord). Recharge ce qui en dépend."""
        new = [Path(f) for f in folders if f]
        if new != self.layers:
            self.layers = new
            self.reload()

    def reload(self) -> None:
        self.errors = []
        self._images.clear()
        self._derives = {}
        self._paths.clear()
        self._stat.clear()
        draw.reset_caches()
        f = self.dir / "pack.json"
        try:
            self.manifest = read_json(f)
        except Exception as exc:
            self.manifest = {}
            self.errors.append(tr("pack.json illisible ({f}) : {e}", f=f, e=exc))
        draw.COUNT_DESCENDERS = bool(self.defauts.get("compter_jambages", True))
        if self._format_declare() is None:
            self.errors.append(tr("Pack {p} : `format` absent ou invalide dans pack.json (attendu : [largeur, hauteur] en pixels, par exemple [750, 1050])", p=self.id))
        if int(self.manifest.get("api", 1)) > API_VERSION:
            self.errors.append(tr("Pack {p} : API {api} plus récente que celle de l'application", p=self.id, api=self.manifest["api"]))
        brut = self._load_dir("types", "Type")
        perso = self._lire_types_perso(brut)
        self.types = self._resolve_types({**brut, **{k: v["obj"] for k, v in perso.items() if v["obj"] is not None}})
        self.styles = resoudre_styles(self._load_dir("styles", "Style", with_user=True), self.errors)
        self._ajouter_styles_perso(perso)
        self.degrades = entrees_palette.degrades_valides(self._load_dir("degrades", "Dégradé", with_user=True, distinct=True), self.errors)
        self.couleurs_nommees = couleurs_nommees.valides(self._load_dir("couleurs", "Couleur", with_user=True, distinct=True), self.errors)
        self.tables = dict(self._load_dir("tables", "Table"))
        self.collections_def = collections_pack.charger(self)
        self.oublier_collections()
        self.nodes = load_nodes([self.dir / "noeuds"], self.errors)
        for n in self.nodes.values():
            if n.dir.resolve().parent != BUILTIN.resolve():        # nœud propre au pack : soumis à l'autorisation
                n.guard = lambda: self.allow_code
        self._load_fonts()
        self._classer_types_perso(perso)

    def _lire_types_perso(self, du_pack: dict) -> dict[str, dict]:
        """Dossiers `types_perso/<id>/type.json` de l'utilisateur : {id: {dossier, chemin, obj, invalide}}. Un type personnel ne remplace jamais un type du pack."""
        res: dict[str, dict] = {}
        self.dirs_perso = []
        if self.user is None:
            return res
        from . import types_perso as tp
        tp.migrer_anciens(self.user)
        racine = self.user / tp.DOSSIER
        if not racine.is_dir():
            return res
        for d in sorted(p for p in racine.iterdir() if p.is_dir() and not p.name.startswith(".")):          # « .import_… » : import en cours ou interrompu
            f = d / "type.json"
            meta = {"dossier": str(d), "chemin": str(f), "obj": None, "invalide": []}
            res[d.name] = meta
            self.dirs_perso.append(d)
            try:
                obj = read_json(f)
                if not isinstance(obj, dict):
                    raise ValueError("contenu inattendu")
                obj["id"] = d.name                         # le nom du dossier est l'identifiant
                obj["_origine"], obj["_chemin"] = "USERDATA", str(f)
                if d.name in du_pack:
                    meta["invalide"].append(tr("identifiant « {i} » déjà pris par un type du pack", i=d.name))
                else:
                    meta["obj"] = obj
            except Exception as exc:
                meta["invalide"].append(tr("fichier illisible : {e}", e=exc))
        return res

    def _ajouter_styles_perso(self, perso: dict[str, dict]) -> None:
        """Styles (variantes) rangés dans les dossiers des types personnels ; ils ne remplacent jamais un style existant."""
        ajoutes = {}
        for meta in perso.values():
            for p in sorted((Path(meta["dossier"]) / "styles").glob("*.json")):
                try:
                    obj = read_json(p)
                    obj["id"] = entrees_palette.id_sur(obj.get("id"), p.stem)
                    if obj["id"] in self.styles or obj["id"] in ajoutes:
                        self.errors.append(tr("Style {s} du type personnel {t} ignoré : identifiant déjà pris", s=p.name, t=Path(meta["dossier"]).name))
                        continue
                    obj["_origine"], obj["_chemin"] = "USERDATA", str(p)
                    ajoutes[obj["id"]] = obj
                except Exception as exc:
                    self.errors.append(tr("Style invalide {s} : {e}", s=p.name, e=exc))
        if ajoutes:
            self.styles = dict(sorted({**self.styles, **ajoutes}.items(), key=lambda kv: (kv[1].get("ordre", 999), kv[1].get("groupe", ""), kv[1].get("nom", ""))))

    def _classer_types_perso(self, perso: dict[str, dict]) -> None:
        """Vérifie chaque type personnel : ceux qui ne peuvent pas servir ici sont retirés de `types` (et leurs styles de `styles`), avec leurs raisons."""
        from . import types_perso as tp
        self.types_perso, self.types_indisponibles = {}, {}
        retires: set[str] = set()
        for tid, meta in perso.items():
            t = self.types.get(tid) if meta["obj"] is not None else None
            styles = tp.styles_du_type(self, tid) if t is not None else {}
            if t is None:
                raisons, avert = list(meta["invalide"]) or ["type introuvable"], []
                fiche = (meta["obj"] or {}).get("perso") or {}
            else:
                fiche = t.get("perso") or {}
                raisons, avert = tp.verifier(self, t, list(styles.values()))
            origine = fiche.get("origine") or {}
            info = {"id": tid, "nom": (t or {}).get("nom") or tid, "chemin": meta["chemin"], "dossier": meta["dossier"], "origine": origine, "compatible": fiche.get("compatible"),
                    "raisons": raisons, "avertissements": avert, "etat": "indisponible" if raisons else "ok",
                    "fichiers_styles": list(styles.values()), "origine_type": origine.get("type"),
                    "styles": {sid: (st.get("perso") or {}).get("origine", {}).get("style") for sid, st in styles.items()
                               if (st.get("perso") or {}).get("origine", {}).get("style")}}
            self.types_perso[tid] = info
            if raisons:
                self.types_indisponibles[tid] = info
                self.errors.append(tr("Type personnel « {t} » mis de côté : {r}", t=info["nom"], r="; ".join(raisons)))
                if meta["obj"] is not None:                  # (un identifiant pris par le pack : le type du pack reste)
                    self.types.pop(tid, None)
                retires.update(styles)
        for sid in retires:
            self.styles.pop(sid, None)

    def _resolve_types(self, raw: dict) -> dict:
        """Héritage des types : « herite » reprend le graphe du type parent, la fille complète ou remplace instance par instance
        (une instance à null est retirée). Les types « abstrait » ne servent que de parent : ils ne sont pas proposés."""
        done: dict[str, dict] = {}

        def build(tid: str, chain: tuple) -> dict | None:
            if tid in done:
                return done[tid]
            t = raw.get(tid)
            if t is None:
                return None
            if tid in chain:
                self.errors.append(tr("Type {t} : héritage circulaire ({c})", t=tid, c=" > ".join(chain + (tid,))))
                return None
            if t.get("herite"):
                par = build(t["herite"], chain + (tid,))
                if par is None:
                    self.errors.append(tr("Type {t} : parent « {p} » introuvable", t=tid, p=t["herite"]))
                    return None
                out = copy.deepcopy(par)
                out.pop("abstrait", None)
                for k, v in t.items():
                    if k != "graphe":
                        out[k] = copy.deepcopy(v)
                for iid, inst in (t.get("graphe") or {}).items():
                    if inst is None:
                        out["graphe"].pop(iid, None)
                    elif iid in out["graphe"]:
                        out["graphe"][iid] = deep_merge(out["graphe"][iid], inst)
                    else:
                        out["graphe"][iid] = copy.deepcopy(inst)
            else:
                out = copy.deepcopy(t)
            out["_parent"] = t.get("herite")
            done[tid] = out
            return out

        for tid in raw:
            build(tid, ())
        self.abstraits = {k for k, v in raw.items() if v.get("abstrait")}
        return {k: v for k, v in done.items() if k not in self.abstraits}

    def upgrade(self, card: dict) -> dict:
        """Cartes d'une version précédente du pack dont l'identifiant de type a été renommé (`renommages_types` du pack.json) :
        renvoie la carte elle-même si rien à faire, sinon une copie superficielle au type à jour."""
        t = card.get("type")
        if t in self.types:
            return card
        if t in self.types_indisponibles:                  # type personnel mis de côté : retour au type d'origine
            from . import types_perso as tp
            return tp.repli(self, card)
        r = (self.manifest.get("renommages_types") or {}).get(t)
        if not r:
            return card
        new = r.get("par_style", {}).get((card.get("style_origine") or {}).get("id"), r.get("defaut"))
        return {**card, "type": new} if new in self.types else card

    def _load_dir(self, sub: str, label: str, with_user: bool = False, distinct: bool = False) -> dict:
        """Fichiers JSON d'un sous-dossier du pack (puis de celui de l'utilisateur, qui les remplace), triés par `ordre`, `nom`.
        `distinct` (dégradés) : un ajout de l'utilisateur ou d'un fichier ne remplace jamais une entrée du pack ; s'il porte le même identifiant avec un
        autre contenu, il garde sa place à part (identifiant `…~perso` ou `…~fichier`, nom suivi de « (perso) » ou « (fichier) »)."""
        res: dict[str, dict] = {}
        for base, origin in [(self.dir, "DATA"), (self.user, "USERDATA")] + [(l, "FICHIER") for l in reversed(self.layers)]:
            if base is None or (origin != "DATA" and not with_user):
                continue
            for p in sorted((base / sub).glob("*.json")):
                try:
                    obj = read_json(p)
                    obj["id"] = entrees_palette.id_sur(obj.get("id"), p.stem)
                    obj["_origine"] = origin
                    obj["_chemin"] = str(p)
                    if distinct and obj["id"] in res:
                        ancien = res[obj["id"]]
                        if (ancien.get("nom"), ancien.get("stops"), ancien.get("couleur")) == (obj.get("nom"), obj.get("stops"), obj.get("couleur")):
                            continue                                  # identique : on garde la première origine
                        obj["id"] = f'{obj["id"]}~{origin.lower() if origin != "FICHIER" else "fichier"}'
                        if obj.get("nom") == ancien.get("nom"):
                            obj["nom"] = f'{obj.get("nom", p.stem)} ({"perso" if origin == "USERDATA" else "fichier"})'
                    res[obj["id"]] = obj
                except Exception as exc:
                    self.errors.append(tr("{l} invalide {f} : {e}", l=label, f=p.name, e=exc))
        return dict(sorted(res.items(), key=lambda kv: entrees_palette.cle_tri(kv[1])))

    def _load_fonts(self) -> None:
        for base in (self.dir, self.user, *self.dirs_perso, *self.layers):
            if base is None:
                continue
            for p in sorted((base / "polices").rglob("*")) if (base / "polices").is_dir() else []:
                if p.suffix.lower() in (".ttf", ".otf") and str(p) not in _loaded_fonts:
                    fid = QFontDatabase.addApplicationFont(str(p))
                    if fid < 0:
                        self.errors.append(tr("Police illisible : {f}", f=p.name))
                        _loaded_fonts[str(p)] = []
                    else:
                        _loaded_fonts[str(p)] = list(QFontDatabase.applicationFontFamilies(fid))

    def font_sources(self) -> dict[str, str]:
        """{famille: « fournie » | « perso »} des polices installées par ce pack (dossier du pack, puis de l'utilisateur)."""
        out: dict[str, str] = {}
        for base, tag in [(self.dir, "fournie"), (self.user, "perso")] + [(d, "perso") for d in self.dirs_perso] + [(l, "perso") for l in self.layers]:
            if base is None or not (base / "polices").is_dir():
                continue
            for p in (base / "polices").rglob("*"):
                for fam in _loaded_fonts.get(str(p), []):
                    out.setdefault(fam, tag)
        return out

    # ------------------------------------------------------------------ accès
    @property
    def id(self) -> str:
        return self.manifest.get("id", self.dir.name)

    @property
    def nom(self) -> str:
        return self.manifest.get("nom", self.id)

    @property
    def format(self) -> list[int]:
        return list(self._format_declare() or FORMAT_NEUTRE)

    def _format_declare(self):
        f = self.manifest.get("format")
        if isinstance(f, (list, tuple)) and len(f) == 2 and all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in f):
            return list(f)
        return None

    @property
    def police_defaut(self) -> str:
        return self.defauts.get("police") or draw.POLICE_REPLI

    @property
    def defauts(self) -> dict:
        return self.manifest.get("defauts", {})

    def bibliotheque(self, role: str):
        """Dossier d'images (sous `images/`) déclaré par le pack pour un rôle de bibliothèque (« fonds »…), ou None s'il n'en déclare pas."""
        return (self.manifest.get("bibliotheques") or {}).get(role) or None

    def node_of(self, inst: dict | None):
        """Nœud d'une instance du graphe (développé pour ses blocs `blocs` s'il en déclare), ou None si le nœud est inconnu."""
        node = self.nodes.get((inst or {}).get("noeud"))
        if node is None or not inst.get("blocs") or not isinstance(node.brut.get("blocs"), dict):
            return node
        cle = (node.id, json.dumps(inst["blocs"], sort_keys=True))
        res = self._derives.get(cle)
        if res is None:
            res = self._derives[cle] = node.avec_blocs(inst["blocs"])
        return res

    def format_of(self, type_id: str) -> list[int]:
        """Format de sortie d'un type : celui du type s'il en déclare un, sinon celui du pack."""
        return list((self.types.get(type_id) or {}).get("format") or self.format)

    def table(self, name: str) -> dict:
        return self.tables.get(name, {})

    @staticmethod
    def _defaut_moteur(name: str):
        """Valeur d'un réglage `defauts` que le pack ne déclare pas (les nœuds fournis s'y réfèrent par « $defauts.x »)."""
        return {"police": draw.POLICE_REPLI, "deux_lignes_auto": False, "gain_deux_lignes": draw.GAIN_DEUX_LIGNES_DEFAUT,
                "interligne_auto": False, "espace_lignes": draw.ESPACE_LIGNES_DEFAUT, "suit_taille_max": False, "suit_rapport": 100, "tabulation": 2.0}.get(name)

    def token(self, ref: str):
        """Résout « $defauts.x », « $images.x », « $tables.x » (None si inconnu)."""
        kind, _, name = ref[1:].partition(".")
        if kind == "defauts":
            return self.defauts.get(name, self._defaut_moteur(name))
        if kind == "images":
            return (self.manifest.get("ressources", {}).get("images") or {}).get(name)
        if kind == "tables":
            return self.tables.get(name)
        if kind == "collections":
            cid, autre = collections_pack.lire_jeton(ref)
            col = self.collection(cid)
            return collections_pack.avec_autre(col["entrees"], autre) if col else None
        return None

    # ------------------------------------------------------------------ fichiers
    def abspath(self, rel) -> Path | None:
        if not rel:
            return None
        p = Path(rel)
        if p.is_absolute() or ".." in p.parts:          # une carte ne peut pas pointer hors des dossiers d'images
            return None
        now = time.monotonic()
        hit = self._paths.get(rel)
        if hit is not None and now - hit[0] < 2.0:          # chercher le fichier dans 3 dossiers à chaque rendu coûte cher (surtout sous Windows)
            return hit[1]
        for base in (*self.layers, self.user, *self.dirs_perso, self.dir):
            if base is not None and (base / "images" / p).exists():
                self._paths[rel] = (now, base / "images" / p)
                return base / "images" / p
        return self.dir / "images" / p

    def image(self, rel) -> QImage | None:
        p = self.abspath(rel)
        if p is None:
            return None
        now = time.monotonic()
        chk = self._stat.get(str(p))
        if chk is None or now - chk[0] > 1.5:                # fichier modifié sur disque : repris au plus tard 1,5 s après
            try:
                chk = (now, p.stat().st_mtime_ns)
            except OSError:
                self._stat.pop(str(p), None)
                return None
            self._stat[str(p)] = chk
        key = (str(p), chk[1])
        img = self._images.get(key)
        if img is None:
            img = QImage(str(p))
            if img.isNull():
                return None
            img = img.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            self._images[key] = img
        return img
