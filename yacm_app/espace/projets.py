"""Projets (decks) : liste, création, copie, renommage, corbeille, ouverture, export et import de deck."""
from __future__ import annotations


import copy
import shutil
import time
from pathlib import Path


from yacm_engine import deck_valide, fichiers, i18n
from yacm_engine.i18n import dname, tr


from .commun import _log, deep_merge, read_json, slugify, write_json


class ProjetsMixin:
    """Projets (decks) : liste, création, copie, renommage, corbeille, ouverture, export et import de deck."""

    CORBEILLE_JOURS = 30                                # durée de conservation d'un deck supprimé (réglable : config.json, clé « corbeille_jours »)


    def projects(self) -> list[tuple[str, str]]:
        """[(slug, nom)] des decks du pack actif (un deck sans champ « pack » est proposé avec tous les packs)."""
        out = []
        for p in sorted((self.user / "PROJETS").iterdir()):
            if p.is_dir():
                try:
                    obj = read_json(p / "deck.json") if (p / "deck.json").exists() else {}
                except Exception:
                    obj = {}
                if obj.get("pack") not in (None, "", self.pack.id if self.pack else None):
                    continue
                out.append((p.name, dname(obj, "nom") if obj.get("nom") else p.name))
        return out


    # ------------------------------------------------------------------ bibliothèque de projets
    def project_infos(self) -> list[dict]:
        """Tous les decks de PROJETS (tous packs) : slug, nom, pack, version du pack, nombre de cartes, date de dernière modif.,
        première carte (vignette), compatible (= du pack actif), courant. Triés du plus récemment modifié au plus ancien."""
        out = []
        base = self.user / "PROJETS"
        for p in base.iterdir():
            if not p.is_dir():
                continue
            try:
                obj = read_json(p / "deck.json") if (p / "deck.json").exists() else {}
            except Exception:
                obj = {}
            cards = {c.name: c for c in fichiers.cartes_dans(p)}
            order = [n for n in obj.get("ordre", []) if n in cards]
            ordered = [cards[n] for n in order] + sorted((c for n, c in cards.items() if n not in order), key=lambda c: c.stat().st_mtime)
            stamps = [p.stat().st_mtime] + [c.stat().st_mtime for c in cards.values()] + ([(p / "deck.json").stat().st_mtime] if (p / "deck.json").exists() else [])
            pid = obj.get("pack") or ""
            ver = ""
            if ordered:                                           # la version du pack est écrite dans chaque carte
                try:
                    ver = (fichiers.read(ordered[0]).get("pack") or {}).get("version", "")
                except Exception:                              # carte illisible : la version reste vide
                    _log.debug("version du pack illisible dans %s", ordered[0], exc_info=True)
            out.append({"slug": p.name, "dir": p, "nom": dname(obj, "nom") if obj.get("nom") else p.name, "pack": pid, "version": ver,
                        "cartes": len(cards), "date": max(stamps), "premiere": ordered[0] if ordered else None,
                        "compatible": pid in ("", self.pack.id if self.pack else None),
                        "courant": self.project is not None and p.resolve() == self.project.resolve()})
        out.sort(key=lambda d: -d["date"])
        return out


    def _unique_project_dir(self, nom: str) -> Path:
        base = self.user / "PROJETS"
        slug = slugify(nom)
        p, n = base / slug, 2
        while p.exists():
            p = base / f"{slug}_{n}"
            n += 1
        return p


    def deck_name_of(self, slug: str) -> str:
        f = self.user / "PROJETS" / slug / "deck.json"
        try:
            return dname(read_json(f), "nom") if f.exists() else slug
        except Exception:
            return slug


    def duplicate_project(self, slug: str) -> str:
        """Copie complète d'un deck (cartes + ressources) sous le nom « … (copie) ». Renvoie le slug de la copie."""
        src = self.user / "PROJETS" / slug
        nom = (read_json(src / "deck.json").get("nom") if (src / "deck.json").exists() else None) or slug
        dest = self._unique_project_dir(f"{nom} (copie)")
        shutil.copytree(src, dest)
        d = read_json(dest / "deck.json") if (dest / "deck.json").exists() else {"pack": self.pack.id, **copy.deepcopy(self.DECK_DEFAULT)}
        d["nom"] = f"{nom} (copie)"
        write_json(dest / "deck.json", d)
        _log.info("projet dupliqué : %s -> %s", slug, dest.name)
        return dest.name


    def rename_project_slug(self, slug: str, nom: str) -> None:
        """Change le nom affiché d'un deck (le dossier garde son nom)."""
        f = self.user / "PROJETS" / slug / "deck.json"
        d = read_json(f) if f.exists() else {"pack": self.pack.id, **copy.deepcopy(self.DECK_DEFAULT)}
        d["nom"] = nom
        write_json(f, d)
        cfg = self._recents_valides()
        for r in cfg:
            if r.get("type") == "projet" and r.get("id") == slug:
                r["nom"] = nom
        self.set_config("recents", cfg)


    def delete_project(self, slug: str) -> None:
        """Met un deck à la corbeille (le deck ouvert doit être fermé avant) : il reste restaurable `CORBEILLE_JOURS` jours."""
        target = self.user / "PROJETS" / slug
        if self.project is not None and target.resolve() == self.project.resolve():
            raise ValueError(tr("Ce deck est ouvert : fermez-le d'abord."))
        nom = (read_json(target / "deck.json").get("nom") if (target / "deck.json").exists() else None) or slug
        base = self.user / "CORBEILLE"
        base.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        dest, n = base / f"{stamp}_{slug}", 2
        while dest.exists():
            dest = base / f"{stamp}_{slug}_{n}"
            n += 1
        shutil.move(str(target), str(dest))
        write_json(dest / "corbeille.json", {"slug": slug, "nom": nom, "supprime": time.time()})
        self.set_config("recents", [r for r in self.config().get("recents", []) if not (r.get("type") == "projet" and r.get("id") == slug)])
        _log.info("projet mis à la corbeille : %s", slug)


    def corbeille(self) -> list[dict]:
        """Decks à la corbeille, du plus récemment supprimé au plus ancien : {id, slug, nom, supprime, cartes, dir}."""
        out = []
        for p in sorted((self.user / "CORBEILLE").glob("*")) if (self.user / "CORBEILLE").is_dir() else []:
            if not p.is_dir():
                continue
            try:
                m = read_json(p / "corbeille.json")
            except Exception:
                m = {}
            out.append({"id": p.name, "slug": m.get("slug") or p.name, "nom": m.get("nom") or p.name, "dir": p,
                        "supprime": float(m["supprime"]) if isinstance(m.get("supprime"), (int, float)) and not isinstance(m.get("supprime"), bool) else p.stat().st_mtime, "cartes": len(fichiers.cartes_dans(p))})
        return sorted(out, key=lambda d: -d["supprime"])


    def restaurer_projet(self, ident: str) -> str:
        """Remet un deck de la corbeille dans les projets (sous son nom, ou « … (restauré) » si ce nom est pris). Renvoie son nouveau slug."""
        src = self.user / "CORBEILLE" / ident
        if not src.is_dir() or src.parent != self.user / "CORBEILLE":
            raise ValueError(tr("Ce deck n'est plus dans la corbeille."))
        try:
            m = read_json(src / "corbeille.json")
        except Exception:
            m = {}
        slug = m.get("slug") or ident
        dest = self.user / "PROJETS" / slug
        if dest.exists():
            dest = self._unique_project_dir(f"{m.get('nom') or slug} (restauré)")
        shutil.move(str(src), str(dest))
        (dest / "corbeille.json").unlink(missing_ok=True)
        _log.info("projet restauré : %s -> %s", ident, dest.name)
        return dest.name


    def supprimer_definitivement(self, ident: str) -> None:
        src = self.user / "CORBEILLE" / ident
        if src.is_dir() and src.parent == self.user / "CORBEILLE":
            shutil.rmtree(src)
            _log.info("projet supprimé définitivement : %s", ident)


    def vider_corbeille(self) -> int:
        n = 0
        for d in self.corbeille():
            self.supprimer_definitivement(d["id"])
            n += 1
        return n


    def purger_corbeille(self) -> int:
        """Supprime définitivement les decks restés plus de `corbeille_jours` jours à la corbeille. Renvoie leur nombre."""
        jours = self.config().get("corbeille_jours", self.CORBEILLE_JOURS)
        if not isinstance(jours, (int, float)) or isinstance(jours, bool) or jours < 0:
            jours = self.CORBEILLE_JOURS
        limite, n = time.time() - jours * 86400, 0
        for d in self.corbeille():
            if d["supprime"] < limite:
                self.supprimer_definitivement(d["id"])
                n += 1
        return n


    def examples(self) -> list[tuple[str, str]]:
        """[(slug, nom)] des decks exemples livrés par le pack actif (dossier `exemples/`)."""
        out = []
        base = self.pack.dir / "exemples" if self.pack else None
        for p in sorted(base.glob("*")) if base and base.is_dir() else []:
            if p.is_dir() and (p / "deck.json").exists():
                try:
                    out.append((p.name, dname(read_json(p / "deck.json"), "nom")))
                except Exception:
                    out.append((p.name, p.name))
        return out


    def create_project(self, nom: str) -> Path:
        base = self.user / "PROJETS"
        slug = slugify(nom)
        p, n = base / slug, 2
        while p.exists():
            p = base / f"{slug}_{n}"
            n += 1
        p.mkdir(parents=True)
        write_json(p / "deck.json", {"nom": nom, "pack": self.pack.id, **copy.deepcopy(self.DECK_DEFAULT)})
        self.add_recent("projet", p.name, nom)
        return p


    def open_project(self, slug: str) -> None:
        self.serie_portee = None            # mémoire de « ne plus me rappeler » : valable pour la session, redemandée à chaque deck / pack
        self.journal_reset()
        target = self.user / "PROJETS" / slug
        if self.session and Path(self.session["dir"]) != target:
            self.end_session(keep_project=True)
        self.project = target
        self.apply_layers()
        self.purger_deck()                                  # références à des cartes supprimées, laissées par une ancienne version
        _log.info("projet ouvert : %s", target)
        self.notifier_ouverture()
        try:
            self.add_recent("projet", slug, self.deck().get("nom", slug))
        except Exception:                                      # la liste des récents ne doit jamais empêcher l'ouverture
            _log.warning("projet non ajouté aux récents : %s", slug, exc_info=True)


    def _sauver_corrompu(self, f: Path) -> None:
        """deck.json illisible : on en garde une copie (deck.json.corrompu[N]) AVANT que le prochain enregistrement ne l'écrase, et on prévient."""
        try:
            f = Path(f)
            if not f.exists():
                return
            data = f.read_bytes()
            for k in range(0, 100):
                dest = f.with_name(f.name + ".corrompu" + (str(k + 1) if k else ""))
                if dest.exists():
                    if dest.read_bytes() == data:
                        return                                    # déjà sauvegardé (le deck est relu souvent)
                    continue
                dest.write_bytes(data)
                self.avertissements.append(tr("Le fichier du deck est illisible. Une copie a été conservée : {f}", f=str(dest)))
                _log.error("deck illisible, copie conservée : %s", dest)
                return
        except OSError:
            _log.exception("sauvegarde du deck illisible impossible")


    def deck(self) -> dict:
        if self.project is None:
            return {"nom": "", **copy.deepcopy(self.DECK_DEFAULT)}
        f = self.project / "deck.json"
        d = {"nom": self.project.name}
        try:
            if f.exists():
                d.update(self._versionne(read_json(f), f, self.SCHEMA_DECK, self.ETAPES_DECK, "deck.json"))
        except Exception:
            self._sauver_corrompu(f)
        d = deep_merge({"nom": d["nom"], **copy.deepcopy(self.DECK_DEFAULT)}, d)
        d = deck_valide.normaliser(d, self.DECK_DEFAULT)
        d["ordre"] = d["ordre"] if isinstance(d.get("ordre"), list) else []
        return d


    def save_deck(self, deck: dict) -> None:
        if self.project is not None:
            deck = {**deck, "schema": max(self.SCHEMA_DECK, deck.get("schema", 0) if isinstance(deck.get("schema"), int) else 0)}
            write_json(self.project / "deck.json", deck)


    def langue_choisie(self) -> str | None:
        """Langue des cartes choisie à la main pour le projet ouvert (None : automatique, la langue de l'interface)."""
        return (self.deck().get("langue_cartes") or None) if self.project is not None else None


    def langue_cartes(self) -> str | None:
        """Langue d'impression des cartes : celle du deck si elle a été choisie, sinon celle de l'interface quand le pack la fournit (None : le français d'origine)."""
        lg = self.langue_choisie() or i18n.current()
        return lg if lg != "fr" and self.pack.fournit(lg) else None


    def set_langue_cartes(self, code: str | None) -> None:
        """`code` : une langue (« fr » compris, fixée pour le deck) ou None / « auto » pour suivre la langue de l'interface."""
        d = self.deck()
        d["langue_cartes"] = code if code and code != "auto" else None
        self.save_deck(d)


    def rename_project(self, nom: str) -> None:
        d = self.deck()
        d["nom"] = nom
        self.save_deck(d)


    def set_order(self, names: list[str]) -> None:
        d = self.deck()
        d["ordre"] = names
        self.save_deck(d)


    # ------------------------------------------------------------------ decks en fichier (.yacmdeck)
    def export_deck_file(self, path, embarque: str = "complet", slug: str | None = None) -> int:
        """Écrit le deck courant (ou le projet `slug`) dans un fichier .yacmdeck (cartes dans l'ordre du deck). Renvoie le nombre de cartes."""
        if slug is None:
            if self.project is None:
                raise ValueError(tr("Aucun deck ouvert."))
            deck, files = self.deck(), self.card_files()
        else:
            info = next((i for i in self.project_infos() if i["slug"] == slug), None)
            if info is None:
                raise ValueError(tr("Deck introuvable."))
            deck = {**copy.deepcopy(self.DECK_DEFAULT), **read_json(info["dir"] / "deck.json")} if (info["dir"] / "deck.json").exists() else {"nom": slug, **copy.deepcopy(self.DECK_DEFAULT)}
            cs = {c.name: c for c in fichiers.cartes_dans(info["dir"])}
            files = [cs[n] for n in deck.get("ordre", []) if n in cs] + [c for n, c in sorted(cs.items()) if n not in deck.get("ordre", [])]
        cartes = {}
        for f in files:
            cartes[f.name] = fichiers.read(f, self.pack)["carte"]
        deck = deck_valide.purger_cartes(self.deck_pour_partage(deck), cartes)      # sans calage, avec les profils d'impression d'origine ; ni ordre ni quantité d'une carte absente
        deck["pack"] = self.pack.id
        if slug is not None:                                   # les ressources du projet exporté, pas celles du deck ouvert
            res = self.user / "PROJETS" / slug / "ressources"
            self.pack.set_layers([res] if res.is_dir() else [])
        try:
            fichiers.write_deck(path, deck, cartes, self.pack, embarque)
        finally:
            if slug is not None:
                self.apply_layers()
        self.add_recent("fichier", str(Path(path).resolve()), Path(path).name)
        return len(cartes)


    def import_deck_file(self, path) -> Path:
        """Crée un nouveau deck (dossier de PROJETS) avec le contenu d'un .yacmdeck. Le pack doit déjà être le bon (voir check_file)."""
        data = fichiers.read(path, self.pack)
        if data.get("genre") != "deck":
            raise ValueError(tr("« {f} » n'est pas un deck.", f=Path(path).name))
        d = data["deck"]
        folder = self.create_project(d.get("nom") or Path(path).stem)
        self._write_deck_folder(folder, data)
        fichiers.extract_assets(path, folder / "ressources", self.pack)
        return folder
