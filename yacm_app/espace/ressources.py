"""Images, polices, dégradés, couleurs favorites et mentions prédéfinies."""
from __future__ import annotations


import copy
import time
from pathlib import Path

from PySide6.QtGui import QFontDatabase, QImage



from .commun import IMG_EXTS, _log, read_json, slugify, write_json
from yacm_engine import droits_palettes
from yacm_engine import recherche_palette as rech
from yacm_engine.i18n import tr


class RessourcesMixin:
    """Images, polices, dégradés, couleurs favorites et mentions prédéfinies."""

    NB_COULEURS = 30

    DOSSIER_IMAGES_REPLI = "IMAGES"            # dossier d'images de l'utilisateur quand le pack ne déclare pas `bibliotheques.illustrations`


    @property
    def img_root(self) -> Path:
        return self.pack.dir / "images"


    @property
    def img_user(self) -> Path:
        return self.pack.user / "images"


    def format_of(self, type_id) -> tuple[int, int]:
        return tuple(self.pack.format_of(type_id)) if type_id in self.types else tuple(self.pack.format)


    # ------------------------------------------------------------------ polices
    def font_list(self) -> list[dict]:
        """[{famille, source}] : polices du pack d'abord, puis celles du système."""
        src = self.pack.font_sources() if self.pack else {}
        out = [{"famille": f, "source": s} for f, s in sorted(src.items(), key=lambda kv: (kv[1] != "fournie", kv[0].lower()))]
        have = set(src)
        out += [{"famille": f, "source": "système"} for f in QFontDatabase.families() if f not in have]
        return out


    # ------------------------------------------------------------------ images
    def abspath(self, rel) -> Path | None:
        return self.pack.abspath(rel) if self.pack else None


    def image(self, rel) -> QImage | None:
        return self.pack.image(rel) if self.pack else None


    def list_files(self, sub: str, exts=IMG_EXTS) -> list[str]:
        """Chemins relatifs (SUB/dossier/fichier.png) du pack et de l'utilisateur, sans doublons."""
        seen, out = set(), []
        for base in (*[l / "images" for l in self.pack.layers], self.img_user, self.img_root):
            b = base / sub
            if not b.is_dir():
                continue
            for p in sorted(b.rglob("*")):
                if p.is_file() and p.suffix.lower() in exts and not any(x.startswith(".") for x in p.relative_to(b).parts):
                    rel = f"{sub}/{p.relative_to(b).as_posix()}"
                    if rel not in seen:
                        seen.add(rel)
                        out.append(rel)
        return out


    def origin_of(self, rel: str) -> str:
        p = self.abspath(rel)
        for base in (*[l / "images" for l in self.pack.layers], self.img_user):
            try:
                p.resolve().relative_to(base.resolve())
                return "USERDATA"
            except (ValueError, OSError):                      # hors de ce dossier : on essaie le suivant
                pass
        return "DATA"


    def dossier_images(self) -> str:
        """Dossier (sous `images/`) des images libres de l'utilisateur : celui que le pack déclare pour le rôle « illustrations »."""
        return self.pack.bibliotheque("illustrations") or self.DOSSIER_IMAGES_REPLI


    def import_image(self, src, sub=None, dossier="") -> str:
        """Copie une image dans l'espace utilisateur du pack et renvoie son chemin relatif."""
        sub = sub or self.dossier_images()
        src = Path(src)
        dest_dir = self.img_user / sub / dossier if dossier else self.img_user / sub
        dest_dir.mkdir(parents=True, exist_ok=True)
        for base in (self.img_user, self.img_root):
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
        return f"{sub}/{dest.relative_to(self.img_user / sub).as_posix()}"


    def import_qimage(self, img: QImage, name="collage", sub=None, dossier="") -> str:
        sub = sub or self.dossier_images()
        dest_dir = self.img_user / sub / dossier if dossier else self.img_user / sub
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"{name}_{time.strftime('%Y%m%d_%H%M%S')}.png"
        img.save(str(dest), "PNG")
        return f"{sub}/{dest.relative_to(self.img_user / sub).as_posix()}"


    # ------------------------------------------------------------------ dégradés
    def peinture_degrade(self, did: str) -> dict | None:
        d = self.degrades.get(did)
        if not d:
            return None
        pe = {"type": "degrade", "nom": d.get("nom", did), "stops": copy.deepcopy(d["stops"])}
        if d.get("_origine") == "USERDATA":
            pe["ref"] = did                                    # la carte reste liée à mon dégradé (voir `references_palettes`)
        return pe


    @staticmethod
    def _cle_stops(stops) -> tuple:
        return tuple((round(float(st["pos"]), 3), str(st["couleur"]).lower()) for st in sorted(stops, key=lambda st: st["pos"]))


    def degrade_de(self, peinture: dict) -> tuple[str, dict] | None:
        """Entrée de la bibliothèque qui a exactement ces repères (celle d'un dégradé appliqué à une carte), ou None. Le pack passe avant."""
        if not peinture or peinture.get("type") != "degrade":
            return None
        cle = self._cle_stops(peinture["stops"])
        ordre = {"DATA": 0, "USERDATA": 1, "FICHIER": 2}
        for did, d in sorted(self.degrades.items(), key=lambda kv: ordre.get(kv[1].get("_origine"), 3)):
            try:
                if self._cle_stops(d["stops"]) == cle:
                    return did, d
            except (KeyError, TypeError, ValueError):
                continue
        return None


    def degrade_id_libre(self, nom: str) -> str:
        """Identifiant d'un nouveau dégradé : le nom donné par l'utilisateur, un tiret, un court identifiant unique."""
        import uuid
        base = slugify(nom) or "degrade"
        while True:
            did = f"{base}-{uuid.uuid4().hex[:6]}"
            if did not in self.degrades:
                return did


    def peut_ajouter(self, genre: str) -> bool:
        """Le pack autorise-t-il l'utilisateur à créer ses propres « degrades » ou « couleurs » ? (voir `droits_palettes`)"""
        return droits_palettes.peut_ajouter(self.pack.manifest if self.pack else {}, genre)


    def degrade_modifiable(self, did: str | None) -> bool:
        """Ce dégradé peut-il servir de point de départ à une modification ? Faux pour un dégradé du pack marqué `"modifiable": false`."""
        return droits_palettes.est_modifiable(self.degrades.get(did)) if did else True


    def _verifie_droit(self, genre: str, existant: dict | None) -> None:
        """Créer une entrée exige le droit `ajouter` ; remplacer une des vôtres est toujours permis."""
        if (existant or {}).get("_origine") != "USERDATA" and not self.peut_ajouter(genre):
            raise PermissionError(f"Le pack n'autorise pas d'ajouter de {genre}")


    def save_degrade(self, peinture: dict, nom: str, did: str | None = None, remplacer: bool = False, meta: dict | None = None) -> str:
        """Enregistre un dégradé dans « mes dégradés » : un nouveau (identifiant généré) ou, avec `did`, le remplacement d'un des vôtres. Le groupe, les étiquettes,
        le nuancier et l'ordre d'un dégradé qu'on remplace sont conservés, sauf ceux que `meta` (`{"groupe": …, "tags": …}`) donne. Un dégradé du pack n'est jamais écrasé.
        Un nom déjà pris par une autre entrée lève `NomPrisError` ; avec `remplacer=True` et si l'entrée est à moi, c'est elle qui est écrasée (les cartes qui la citent la
        suivent, l'entrée qu'on éditait reste telle quelle). Lève PermissionError si c'est une création et que le pack l'interdit."""
        self._verifie_droit("degrades", self.degrades.get(did))
        a_moi = (self.degrades.get(did) or {}).get("_origine") == "USERDATA"
        jumeaux = {i: e for i, e in self.degrades.items() if not (a_moi and i.startswith(f"{did}~"))}        # version du fichier du même dégradé (conflit) : pas un autre nom
        mien, verrou = rech.nom_pris(jumeaux, nom, did if a_moi else None)
        if verrou or (mien and not remplacer):
            raise rech.NomPrisError(nom, verrou or mien, bool(verrou))
        return self._sauver_degrade(peinture, nom, mien or did, meta)


    def _sauver_degrade(self, peinture: dict, nom: str, did: str | None, meta: dict | None = None) -> str:
        """Écriture sans contrôle du nom (réparations internes : migration, conflit entre calques) ; `save_degrade` en est la porte d'entrée."""
        if (self.degrades.get(did) or {}).get("_origine") != "USERDATA":
            did = self.degrade_id_libre(nom)
        ancien = self.degrades[did] if did in self.degrades else {}
        cible = Path(ancien["_chemin"]) if ancien.get("_chemin") else self.pack.user / "degrades" / f"{did}.json"
        contenu = {k: copy.deepcopy(v) for k, v in ancien.items() if not k.startswith("_")}
        contenu.update({"id": did, "nom": nom, "stops": copy.deepcopy(peinture["stops"])})
        contenu.setdefault("ordre", 500)
        for cle, valide in (("groupe", rech.groupe_valide), ("tags", rech.etiquettes_valides)):
            if cle in (meta or {}):
                contenu[cle] = valide(meta[cle])
            if not contenu.get(cle):
                contenu.pop(cle, None)
        write_json(cible, contenu)
        self.pack.reload()
        self.copier_degrade_dans_projet(did)
        return did


    def copier_degrade_dans_projet(self, did: str) -> None:
        """Un de vos dégradés utilisé dans le projet ouvert en garde une copie (`ressources/degrades`) : le projet et ses exports le retrouvent."""
        d = self.degrades.get(did)
        if not d or d.get("_origine") != "USERDATA" or self.project is None:
            return
        f = self.project / "ressources" / "degrades" / f"{did}.json"
        contenu = {k: copy.deepcopy(v) for k, v in d.items() if not k.startswith("_")}
        contenu.update({"id": did, "nom": d.get("nom", did), "ordre": d.get("ordre", 500)})
        try:
            if f.exists() and read_json(f) == contenu:
                return
        except (ValueError, OSError):                          # fichier illisible : il est réécrit
            pass
        write_json(f, contenu)
        self.pack.reload()


    def renommer_degrade(self, did: str, nom: str, remplacer: bool = False) -> None:
        """Renomme un des miens (`NomPrisError` si le nom est pris, voir `save_degrade`)."""
        d = self.degrades.get(did)
        if d and d.get("_origine") == "USERDATA":
            self.save_degrade({"stops": d["stops"]}, nom, did, remplacer)


    def supprimer_degrade(self, did: str) -> None:
        """Retire un de vos dégradés de la bibliothèque (jamais celui du pack ; les cartes qui l'utilisent ne changent pas)."""
        d = self.degrades.get(did)
        if d and d.get("_origine") == "USERDATA" and d.get("_chemin"):
            Path(d["_chemin"]).unlink(missing_ok=True)
            self.pack.reload()
            self.oublier_degrade(did)


    @staticmethod
    def _hex(c: str) -> str:
        return str(c).strip().lower()


    # ------------------------------------------------------------------ couleurs unies nommées (favoris), récentes
    def peinture_couleur(self, cid: str) -> dict | None:
        """Peinture d'une couleur nommée : sa couleur et son nom (qui n'est qu'un repère d'affichage)."""
        c = self.couleurs_nommees.get(cid)
        return {"type": "couleur", "couleur": c["couleur"], "nom": c.get("nom", cid)} if c else None


    def couleur_id_libre(self, nom: str) -> str:
        """Identifiant d'une nouvelle couleur nommée : le nom donné, un tiret, un court identifiant unique."""
        import uuid
        base = slugify(nom) or "couleur"
        while True:
            cid = f"{base}-{uuid.uuid4().hex[:6]}"
            if cid not in self.couleurs_nommees:
                return cid


    def save_couleur(self, couleur: str, nom: str, cid: str | None = None, migration: bool = False) -> str:
        """Enregistre une couleur dans « mes couleurs » : une nouvelle (identifiant généré) ou, avec `cid`, le remplacement d'une des vôtres.
        Une couleur du pack n'est jamais écrasée. Lève PermissionError si c'est une création et que le pack l'interdit (`migration` : anciens favoris, toujours repris)."""
        if not migration:
            self._verifie_droit("couleurs", self.couleurs_nommees.get(cid))
        if cid is None or (self.couleurs_nommees.get(cid) or {}).get("_origine") != "USERDATA":
            cid = self.couleur_id_libre(nom)
        ancien = (self.couleurs_nommees.get(cid) or {}).get("_chemin")
        cible = Path(ancien) if ancien else self.pack.user / "couleurs" / f"{cid}.json"
        write_json(cible, {"id": cid, "nom": nom, "ordre": 500, "couleur": self._hex(couleur)})
        self.pack.reload()
        return cid


    def renommer_couleur(self, cid: str, nom: str) -> None:
        c = self.couleurs_nommees.get(cid)
        if c and c.get("_origine") == "USERDATA":
            self.save_couleur(c["couleur"], nom, cid)


    def supprimer_couleur(self, cid: str) -> None:
        """Retire une de vos couleurs (jamais celle du pack ; les cartes qui l'utilisent ne changent pas)."""
        c = self.couleurs_nommees.get(cid)
        if c and c.get("_origine") == "USERDATA" and c.get("_chemin"):
            Path(c["_chemin"]).unlink(missing_ok=True)
            self.pack.reload()


    def _migrer_favorites(self) -> None:
        """Les anciens favoris (liste de `#rrggbb` sans nom, dans `config.json`) deviennent des couleurs nommées de l'utilisateur, nommées par leur code."""
        if self.pack is None:
            return
        cfg = self.config().get("couleurs") or {}
        anciens = [self._hex(c) for c in cfg.get("favorites") or [] if isinstance(c, str)]
        if not anciens:
            return
        deja = {c["couleur"] for c in self.couleurs_nommees.values() if c.get("_origine") == "USERDATA"}
        for c in anciens:
            if c not in deja:
                self.save_couleur(c, c.upper(), migration=True)
                deja.add(c)
        self._ecrire_couleurs("favorites", [])


    def couleurs(self, genre: str) -> list[str]:
        """`genre` : « favorites » (mes couleurs nommées, par nom) ou « recentes »."""
        if genre == "favorites":
            self._migrer_favorites()
            return [c["couleur"] for c in self.couleurs_nommees.values() if c.get("_origine") == "USERDATA"]
        v = (self.config().get("couleurs") or {}).get(genre) or []
        return [self._hex(c) for c in v if isinstance(c, str)][:self.NB_COULEURS]


    def _ecrire_couleurs(self, genre: str, liste: list[str]) -> None:
        tout = dict(self.config().get("couleurs") or {})
        tout[genre] = liste[:self.NB_COULEURS]
        self.set_config("couleurs", tout)


    def noter_couleur(self, c: str) -> None:
        """Couleur unie choisie : en tête des récentes (30 au plus, sans doublon)."""
        c = self._hex(c)
        self._ecrire_couleurs("recentes", [c] + [x for x in self.couleurs("recentes") if x != c])


    def basculer_favorite(self, c: str, nom: str | None = None) -> bool:
        """Ajoute la couleur à mes couleurs (sous `nom`, par défaut son code) ou la retire si elle y est déjà ; renvoie True si elle y est maintenant."""
        self._migrer_favorites()
        c = self._hex(c)
        for cid, e in list(self.couleurs_nommees.items()):
            if e.get("_origine") == "USERDATA" and e["couleur"] == c:
                self.supprimer_couleur(cid)
                return False
        self.save_couleur(c, (nom or "").strip() or c.upper())
        return True


    # ------------------------------------------------------------------ mentions (textes prêts à l'emploi)
    def _load_mentions(self) -> None:
        cats: dict[str, dict] = {}
        for base, origin in ((self.pack.dir, "DATA"), (self.pack.user, "USERDATA")):
            for p in sorted((base / "mentions").glob("*.json")):
                try:
                    obj = read_json(p)
                    cat = cats.setdefault(p.stem, {"id": p.stem, "nom": obj.get("nom", p.stem), "ordre": obj.get("ordre", 99),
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
                    _log.exception("exception rattrapée")
                    self.errors.append(tr("Mentions invalides {f} : {e}", f=p.name, e=exc))
        for cat in cats.values():
            if cat.get("genere") == "classes":
                for c in self.classes:
                    m = c["nom"].upper()
                    if m not in cat["mentions"]:
                        cat["mentions"].append(m)
        self.mention_cats = sorted(cats.values(), key=lambda c: (c["ordre"], c["nom"]))


    def save_mention(self, cat_id: str, texte: str) -> None:
        f = self.pack.user / "mentions" / f"{cat_id}.json"
        cur = next((c for c in self.mention_cats if c["id"] == cat_id), {})
        obj = read_json(f) if f.exists() else {"nom": cur.get("nom", cat_id), "ordre": cur.get("ordre", 99), "mentions": []}
        if texte not in obj["mentions"]:
            obj["mentions"].append(texte)
        write_json(f, obj)
        self._load_mentions()


    def new_mention_cat(self, nom: str) -> str:
        cid = slugify(nom)
        f = self.pack.user / "mentions" / f"{cid}.json"
        if not f.exists():
            write_json(f, {"nom": nom, "ordre": 90, "mentions": []})
        self._load_mentions()
        return cid
