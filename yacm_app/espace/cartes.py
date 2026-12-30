"""La carte : valeurs, titre, nom, styles, objets libres, fichiers (lecture, écriture, versions)."""
from __future__ import annotations


import copy
import time
from pathlib import Path


from yacm_engine import deck_valide, fichiers, migrations, styles as sty, uimodel
from yacm_engine import nommage
from yacm_engine.carte_saine import assainir
from yacm_engine.i18n import tr


from .commun import DEC_Y, MARGE_W, TEXTE_H, TEXTE_L, TEXTE_MARGE_W, _log, slugify


class CartesMixin:
    """La carte : valeurs, titre, nom, styles, objets libres, fichiers (lecture, écriture, versions)."""


    # ------------------------------------------------------------------ modèle de carte (valeurs par adresse)
    @staticmethod
    def val(card: dict, addr: str, default=None):
        return (card.get("valeurs") or {}).get(addr, default)


    @staticmethod
    def setval(card: dict, addr: str, value) -> None:
        card.setdefault("valeurs", {})[addr] = value


    def type_of(self, type_id: str | None) -> dict:
        if type_id in self.types:
            return self.types[type_id]
        return next(iter(self.types.values()), {})


    def instances(self, type_id: str | None) -> list[dict]:
        """Instances de l'interface (contenu, style, calque), dans l'ordre d'affichage."""
        return uimodel.instances(self.pack, self.type_of(type_id)["id"]) if self.types else []


    def params_of(self, type_id: str | None, inst_id: str) -> dict:
        return uimodel.params_of(self.pack, self.type_of(type_id)["id"], inst_id)


    def calques(self, type_id: str | None) -> dict[str, dict]:
        return uimodel.calques(self.pack, self.type_of(type_id)["id"]) if self.types else {}


    def element_specs(self, type_id: str | None) -> dict[str, dict]:
        return uimodel.element_keys(self.pack, self.type_of(type_id)["id"])


    def elements(self, card: dict) -> dict[str, str]:
        return uimodel.elements_of(self.pack, card)


    def el_on(self, card: dict, key: str) -> bool:
        return uimodel.el_on(self.pack, card, key)


    def calque_visible(self, card: dict, inst_id: str) -> bool:
        keys = [k for k, sp in self.element_specs(card.get("type")).items() if sp.get("instance") == inst_id]
        return any(self.el_on(card, k) for k in keys) if keys else True


    # -- titre d'une carte (adresse déclarée par le type : `champ_titre` ; sinon le premier champ « texte » du type)
    def title_addr(self, card: dict) -> str:
        t = self.type_of(card.get("type"))
        if t.get("champ_titre"):
            return t["champ_titre"]
        for inst in self.instances(card.get("type")):
            if any(ch["cle"] == "texte" for ch in inst["champs"]):
                return f"{inst['id']}.texte"
        return "@titre"


    def card_title(self, card: dict) -> str:
        return str(self.val(card, self.title_addr(card), "") or "")


    def set_card_title(self, card: dict, text: str) -> None:
        self.setval(card, self.title_addr(card), text)


    def path_label(self, type_id: str | None, addr: str) -> str:
        """Libellé lisible d'une adresse « instance.entrée »."""
        if addr == "@ordre":
            return tr("Ordre des calques")
        if addr == "@verrous":
            return tr("Verrous des calques")
        iid, _, name = addr.partition(".")
        t = self.type_of(type_id)
        inst = (t.get("graphe") or {}).get(iid) or {}
        node = self.pack.node_of(inst)
        left = tr(inst.get("nom") or (node.nom if node else iid))
        spec = (node.entrees.get(name) if node else None) or {}
        right = tr(spec.get("libelle_court") or {"peinture": "Couleur", "police": "Police", "taille": "Taille", "zone": "Position",
                                               "image": "Image", "actif": "Actif", "texte": "Texte"}.get(name, name))
        return f"{left} › {right}"


    # ------------------------------------------------------------------ styles et cartes
    def new_card(self, style_id: str | None = None) -> dict:
        card = sty.new_card(self.pack, style_id)
        card["id"] = nommage.nouvel_id()
        self._langue_du_projet(card)
        return card


    def _langue_du_projet(self, card: dict) -> dict:
        """Une carte du projet ouvert s'imprime dans la langue des cartes du projet (le français : aucune clé `langue`)."""
        lg = self.langue_cartes()
        if lg:
            card["langue"] = lg
        else:
            card.pop("langue", None)
        return card


    # -- nom visible et identifiant d'une carte (voir yacm_engine/nommage.py)
    @staticmethod
    def card_nom(card: dict) -> str:
        """Nom libre donné à la carte (vide : la galerie et l'export retombent sur son titre)."""
        return str(card.get("nom") or "").strip()


    def card_label(self, card: dict) -> str:
        """Libellé d'une carte : son nom, sinon son titre sans balises, sur une ligne."""
        from yacm_engine.draw import strip_markup
        return (self.card_nom(card) or strip_markup(self.card_title(card))).replace("\n", " ").strip()


    def copie_de(self, card: dict) -> dict:
        """Copie d'une carte, prête à être enregistrée comme une carte de plus : nouvel identifiant."""
        c = copy.deepcopy(card)
        c["id"] = nommage.nouvel_id()
        return c


    def renommer_carte(self, path, nom: str) -> bool:
        """Change le nom visible d'une carte du projet (champ « nom » ; vide = retour au titre). Le fichier, l'identifiant et la place dans le deck
        ne bougent pas. Annulable (journal). Renvoie False si rien n'a changé."""
        p = Path(path)
        card = self.load_card(p)
        nom = " ".join(str(nom or "").split())[:80]
        if nom == self.card_nom(card):
            return False
        with self.journaled(tr("Renommage de la carte"), [p], min_cards=1):
            if nom:
                card["nom"] = nom
            else:
                card.pop("nom", None)
            fichiers.write_card(p, card, self.pack, "aucun")
        return True


    def noms_export(self, files: list, modele: str | None = None) -> dict:
        """{chemin: nom de fichier sans extension} pour les cartes `files` (le deck entier, dans son ordre : le rang est celui du deck)."""
        modele = modele or nommage.modele_du_pack(self.pack)
        out = {}
        for i, f in enumerate(files, 1):
            try:
                c = self.load_card(f)
                out[f] = nommage.nom_export(modele, i, len(files), self.card_label(c) or Path(f).stem, c.get("id") or nommage.id_stable(Path(f).name))
            except Exception:
                out[f] = nommage.nom_export(modele, i, len(files), Path(f).stem, nommage.id_stable(Path(f).name))
        return out


    def style_diff(self, card: dict, style_id: str | None = None) -> dict[str, list]:
        return sty.style_diff(self.pack, card)


    def style_changes(self, card: dict, style_id: str) -> dict[str, int]:
        return sty.style_changes(self.pack, card, style_id)


    def apply_style(self, card: dict, style_id: str, cats: set[str], reset: bool, keep_objects: bool = True) -> dict:
        return sty.apply_style(self.pack, card, style_id, cats, reset, keep_objects)


    def convert_card(self, card: dict, style_id: str, cats: set[str] | None = None, reset: bool = False, keep_objects: bool = True) -> dict:
        return sty.convert_card(self.pack, card, style_id, cats, reset, keep_objects)


    def usable_styles(self, card: dict) -> list[str]:
        return sty.usable_styles(self.pack, card)


    def other_variants(self, card: dict) -> list[str]:
        """Variantes des AUTRES types (les choisir change le type de la carte)."""
        return [sid for sid, st in self.pack.styles.items() if sty.is_variant(st) and st["type"] != card.get("type")]


    def variants_of(self, type_id: str) -> list[str]:
        return sty.variants_of(self.pack, type_id)


    def card_variant(self, card: dict) -> str | None:
        return sty.card_variant(self.pack, card)


    def style_type(self, style_id: str) -> str | None:
        return sty.type_of_style(self.pack, self.pack.styles.get(style_id, {}))


    def save_style(self, card: dict, nom: str, groupe: str = "Mes styles", portee: str = "type") -> str:
        sid = slugify(nom)
        sty.write_user_style(self.pack, sty.save_style(self.pack, card, nom, sid, groupe, portee))
        self.pack.reload()
        card["style_origine"] = {"id": sid, "nom": nom, "snapshot": sty.resolve_style(self.pack, sid, card["type"])}
        return sid


    # ------------------------------------------------------------------ objets libres
    @staticmethod
    def new_object_id(card: dict) -> str:
        used = {o.get("id") for o in card.get("objets", [])}
        n = 1
        while f"o{n}" in used:
            n += 1
        return f"o{n}"


    def make_image_object(self, card: dict, fichier: str) -> dict:
        W, H = self.format_of(card.get("type"))
        img = self.image(fichier)
        s = 1.0
        if img is not None:
            s = min(1.0, 0.73 * W / max(1, img.width()), 0.49 * H / max(1, img.height()))
        return {"id": self.new_object_id(card), "kind": "image", "nom": Path(fichier).stem, "fichier": fichier,
                "x": W / 2, "y": H / 2 - round(H * DEC_Y), "echelle": round(s, 4), "rot": 0, "contour": True, "marge": max(1, round(W * MARGE_W)),
                "dessus": False, "visible": True, "verrou": False}


    def make_text_object(self, card: dict) -> dict:
        W, H = self.format_of(card.get("type"))
        return {"id": self.new_object_id(card), "kind": "texte", "nom": "Encart de texte", "markup": "Texte",
                "x": W / 2, "y": H / 2, "l": round(W * TEXTE_L), "h": round(H * TEXTE_H), "rot": 0, "police": self.pack.police_defaut,
                "taille": None, "gras": False, "italique": False, "align": "center",
                "couleur": {"type": "couleur", "couleur": "#000000"},
                "cadre": {"actif": False, "couleur": "#000000", "epaisseur": 3, "fond": None, "rayon": 0},
                "contour": False, "marge": max(1, round(W * TEXTE_MARGE_W)), "dessus": True, "visible": True, "verrou": False}


    # ------------------------------------------------------------------ configuration
    def _versionne(self, obj: dict, chemin: Path, courant: int, etapes: dict, nom: str) -> dict:
        """Document de réglages amené à la version courante. Plus récent que le logiciel : lu tel quel (clés inconnues conservées),
        numéro de version jamais abaissé, et un avertissement est signalé. Migré depuis une version plus ancienne : l'ancien fichier est copié (`.vN.bak`)."""
        try:
            obj, depart = migrations.monter(obj, "schema", courant, etapes, 1, 1)
        except migrations.TropRecent as exc:
            msg = tr("{n} vient d'une version plus récente de YACM (format {v}) : il est lu tel quel et son numéro de version est conservé.", n=nom, v=exc.version)
            if msg not in self.avertissements:
                self.avertissements.append(msg)
            return obj
        if depart < courant:
            migrations.copie_avant_migration(chemin, depart)
        return obj


    def layer_dirs(self) -> list[Path]:
        """Couches de ressources actives, la plus prioritaire d'abord : fichier ouvert (carte), puis projet courant."""
        out = []
        if self.session and self.session.get("layer"):
            out.append(Path(self.session["layer"]))
        if self.project is not None and (self.project / "ressources").is_dir():
            out.append(self.project / "ressources")
        return out


    def apply_layers(self) -> None:
        if self.pack is not None:
            self.pack.set_layers(self.layer_dirs())


    def unique_card_path(self, slug: str, taken: set[str] | None = None) -> Path:
        return fichiers.nom_libre(self.project, slug, taken)


    def delete_card(self, path) -> None:
        """Supprime le fichier d'une carte du deck ; la suppression est journalisée (annulable) et l'historique de la carte reste cohérent."""
        p = Path(path)
        with self.journaled(tr("Suppression d'une carte"), [p], kind="suppression", min_cards=1):
            p.unlink(missing_ok=True)
            self.purger_deck()                                  # dans l'opération : l'annulation retrouve ainsi le rang et la quantité


    def purger_deck(self) -> bool:
        """Retire du deck ouvert (deck.json) toute référence à une carte dont le fichier n'existe plus : ordre, quantités d'impression.
        Sans cela, une carte supprimée restait écrite dans « ordre » (donc dans un .yacmdeck exporté) et une carte neuve de même nom en reprenait la place et la quantité.
        Renvoie True si le deck a changé."""
        if self.project is None:
            return False
        deck = self.deck()
        propre = deck_valide.purger_cartes(deck, (f.name for f in fichiers.cartes_dans(self.project)))
        if propre == deck:
            return False
        self.save_deck(propre)
        return True


    def card_history(self, path) -> list[dict]:
        k = self._key_of(path) if path else None
        return [v for v in self.journal.history(k) if v["etat"] is not None] if k else []


    def restore_card_version(self, path, vid: int) -> dict:
        """Remet la carte dans l'état de la version `vid` (écrit le fichier ; enregistré comme nouvelle version). Renvoie la carte."""
        k = self._key_of(path)
        v = self.journal.get(vid)
        if not k or v is None or v["etat"] is None:
            raise ValueError(tr("Version introuvable."))
        card = copy.deepcopy(v["etat"])
        self.save_card(card, Path(path))
        stamp = time.strftime("%H:%M:%S", time.localtime(v["t"]))
        self.journal.record(k, card, tr("Restauration de la version de {h}", h=stamp))
        return card


    def card_files(self) -> list[Path]:
        """Cartes du projet, dans l'ordre du deck (les nouvelles à la fin)."""
        if self.project is None:
            return []
        files = {p.name: p for p in fichiers.cartes_dans(self.project)}
        order = [n for n in self.deck()["ordre"] if n in files]
        rest = sorted((n for n in files if n not in order), key=lambda n: files[n].stat().st_mtime)
        return [files[n] for n in order + rest]


    def _complete(self, card: dict) -> dict:
        """Complète une carte lue avec les valeurs par défaut de son style (champs ajoutés depuis par le pack)."""
        card = self.pack.upgrade(assainir(card, self.pack))
        if card.get("type") not in self.types:
            raise ValueError(tr("Type de carte inconnu dans ce pack : {t}", t=card.get("type")))
        base = self.new_card((card.get("style_origine") or {}).get("id"))
        if card.get("type") == base["type"]:
            for k, v in base["valeurs"].items():
                card.setdefault("valeurs", {}).setdefault(k, v)
            for k, v in base["etats"].items():
                card.setdefault("etats", {}).setdefault(k, v)
            for k, v in base["verrous"].items():
                card.setdefault("verrous", {}).setdefault(k, v)
        card.setdefault("objets", [])
        card.setdefault("verrous", {})
        card.setdefault("etats", {})
        card.setdefault("valeurs", {})
        card.setdefault("style_origine", base["style_origine"])
        return card


    def load_card(self, path: Path) -> dict:
        data = fichiers.read(path, self.pack)
        if data.get("genre") != "carte":
            raise ValueError(tr("« {f} » est un deck, pas une carte.", f=Path(path).name))
        card = self._complete(data["carte"])
        card.setdefault("id", nommage.id_stable(Path(path).name))     # carte sans identifiant : repli stable, enregistré à sa prochaine sauvegarde
        if self.project is not None and Path(path).parent.resolve() == self.project.resolve():
            self._langue_du_projet(card)
        return card


    def write_copy(self, card: dict, path: Path, embarque: str = "complet") -> None:
        """Copie de la carte dans un fichier (avec ou sans pack embarqué) : n'intervient ni sur le deck ni sur son ordre."""
        fichiers.write_card(path, card, self.pack, embarque)
        _log.info("copie écrite : %s (%s)", path, embarque)
        self.add_recent("fichier", str(Path(path).resolve()), Path(path).name)


    def save_card(self, card: dict, path: Path) -> None:
        """Enregistre la carte. Si elle appartient au deck courant, sa place est fixée dans l'ordre du deck AVANT l'écriture :
        les cartes sans place explicite étaient triées par date de modification, donc une carte enregistrée passait en dernier."""
        path = Path(path)
        if self.project is not None and path.parent.resolve() == self.project.resolve():
            deck = self.deck()
            ordre = [n for n in deck["ordre"] if (self.project / n).exists() or n == path.name]
            for f in self.card_files():
                if f.name not in ordre:
                    ordre.append(f.name)
            if path.name not in ordre:
                ordre.append(path.name)
            if ordre != deck["ordre"]:
                deck["ordre"] = ordre
                self.save_deck(deck)
        fichiers.write_card(path, card, self.pack, "aucun")
