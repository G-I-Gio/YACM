"""Sessions temporaires (fichier ouvert hors projet), récents, promotion en projet."""
from __future__ import annotations


import copy
import time
from pathlib import Path


from yacm_engine import fichiers
from yacm_engine.i18n import tr


from .commun import _log, deep_merge, slugify, write_json


class SessionsMixin:
    """Sessions temporaires (fichier ouvert hors projet), récents, promotion en projet."""

    RECENTS_MAX = 10


    # ------------------------------------------------------------------ projets (un projet = un deck)
    # ------------------------------------------------------------------ sessions temporaires
    # Règle générale : rien n'est écrit dans PROJETS ni dans la bibliothèque sans geste explicite (créer un deck, Enregistrer,
    # Importer). Un fichier ou un deck d'exemple s'ouvre dans USERDATA/TEMP/<id> ; fermé sans import, le dossier disparaît.
    def _purge_temp(self) -> None:
        import shutil
        shutil.rmtree(self.user / "TEMP", ignore_errors=True)
        (self.user / "TEMP").mkdir(parents=True, exist_ok=True)


    def _new_temp(self, nom: str) -> Path:
        import uuid
        d = self.user / "TEMP" / f"{uuid.uuid4().hex[:8]}-{slugify(nom) or 'fichier'}"
        d.mkdir(parents=True)
        return d


    @staticmethod
    def _fingerprint(folder: Path) -> str:
        """Empreinte du contenu d'un deck (hors ressources) : sert à savoir si la session a été modifiée."""
        import hashlib
        h = hashlib.sha1()
        for p in sorted(folder.rglob("*")):
            rel = p.relative_to(folder)
            if p.is_file() and "ressources" not in rel.parts:
                h.update(rel.as_posix().encode())
                h.update(p.read_bytes())
        return h.hexdigest()


    def _write_deck_folder(self, folder: Path, data: dict) -> None:
        d = data["deck"]
        deck = deep_merge({"nom": d.get("nom", folder.name), **copy.deepcopy(self.DECK_DEFAULT)}, d)
        deck["pack"] = self.pack.id
        write_json(folder / "deck.json", self.ecrire_profils_embarques(folder, deck))
        for name, card in data["cartes"].items():
            fichiers.write_card(folder / name, card, self.pack, "aucun")


    def start_deck_session(self, path) -> Path:
        """Ouvre un .yacmdeck dans un dossier temporaire (rien n'est importé). Le pack doit déjà être le bon (voir check_file)."""
        data = fichiers.read(path, self.pack)
        if data.get("genre") != "deck":
            raise ValueError(tr("« {f} » n'est pas un deck.", f=Path(path).name))
        self.end_session()
        folder = self._new_temp(data["deck"].get("nom") or Path(path).stem)
        self._write_deck_folder(folder, data)
        fichiers.extract_assets(path, folder / "ressources", self.pack)
        self.project = folder
        self.purger_deck()                                  # un fichier fait par une ancienne version peut citer des cartes qu'il ne contient plus
        self.session = {"kind": "deck", "dir": folder, "source": Path(path), "fp": self._fingerprint(folder), "asked": False}
        _log.info("session deck ouverte : %s -> %s", path, folder)
        self.apply_layers()
        self.notifier_ouverture()
        return folder


    def deck_fichier_temporaire(self, path) -> tuple[Path, str]:
        """Contenu d'un .yacmdeck déposé dans un dossier temporaire à part (ni session, ni projet ouvert touchés) : sert à lire ses cartes
        (impression). Le pack du fichier doit être le pack actif. Renvoie (dossier, nom du deck) ; l'appelant supprime le dossier."""
        data = fichiers.read(path, self.pack)
        if data.get("genre") != "deck":
            raise ValueError(tr("« {f} » n'est pas un deck.", f=Path(path).name))
        if (data.get("pack") or {}).get("id") != (self.pack.id if self.pack else None):
            raise ValueError(tr("Ce deck est du pack « {p} » : ouvrez ce pack pour l'utiliser.", p=(data.get("pack") or {}).get("id", "?")))
        nom = data["deck"].get("nom") or Path(path).stem
        folder = self._new_temp(nom)
        self._write_deck_folder(folder, data)
        fichiers.extract_assets(path, folder / "ressources", self.pack)
        return folder, nom


    def start_new_deck_session(self, nom: str) -> Path:
        """Nouveau deck : temporaire tant qu'on n'enregistre pas (rien n'est créé dans PROJETS)."""
        self.end_session()
        self.journal_reset()
        folder = self._new_temp(nom)
        write_json(folder / "deck.json", {"nom": nom, "pack": self.pack.id, **copy.deepcopy(self.DECK_DEFAULT)})
        self.project = folder
        self.session = {"kind": "deck", "dir": folder, "source": None, "nouveau": True, "fp": self._fingerprint(folder), "asked": False}
        self.apply_layers()
        return folder


    def close_project(self) -> None:
        """Ferme le deck / fichier en cours (retour à l'accueil). Une session temporaire est abandonnée ; un projet n'est pas touché."""
        if self.session:
            self.end_session()
        self.project = None
        self.journal_reset()
        self.apply_layers()


    def start_example_session(self, slug: str) -> Path:
        """Un deck d'exemple s'ouvre, lui aussi, en session temporaire."""
        import shutil
        self.end_session()
        self.journal_reset()
        folder = self._new_temp(slug)
        shutil.copytree(self.pack.dir / "exemples" / slug, folder, dirs_exist_ok=True)
        self.project = folder
        self.session = {"kind": "deck", "dir": folder, "source": None, "fp": self._fingerprint(folder), "asked": False}
        self.apply_layers()
        self.notifier_ouverture()
        return folder


    def start_card_session(self, path) -> None:
        """Carte ouverte depuis un fichier : ses ressources (images ajoutées…) vivent dans un dossier temporaire."""
        self.end_session(keep_project=True)
        folder = self._new_temp(Path(path).stem)
        fichiers.extract_assets(path, folder / "ressources", self.pack)
        self.session = {"kind": "card", "dir": folder, "layer": folder / "ressources", "source": Path(path)}
        _log.info("session carte ouverte : %s -> %s", path, folder)
        self.apply_layers()


    def session_modified(self) -> bool:
        s = self.session
        if not s or s["kind"] != "deck" or not Path(s["dir"]).exists():
            return False
        return self._fingerprint(Path(s["dir"])) != s["fp"]


    def end_session(self, keep_project: bool = False) -> None:
        """Abandonne la session (dossier temporaire supprimé). Un deck de session n'est plus le projet courant."""
        import shutil
        s, self.session = self.session, None
        if s:
            _log.info("session fermée (dossier temporaire supprimé) : %s", s["dir"])
            if s["kind"] == "deck" and self.project is not None and Path(s["dir"]) == self.project and not keep_project:
                self.project = None
            shutil.rmtree(s["dir"], ignore_errors=True)
        self.apply_layers()


    def promote_session(self, nom: str | None = None) -> Path:
        """Importe définitivement le deck de session comme projet de l'utilisateur."""
        import shutil
        s = self.session
        if not s or s["kind"] != "deck":
            raise ValueError("aucun deck de session à importer")
        deck = self.deck()
        nom = (nom or deck.get("nom") or "Deck").strip()
        base = self.user / "PROJETS"
        slug = slugify(nom)
        dest, n = base / slug, 2
        while dest.exists():
            dest = base / f"{slug}_{n}"
            n += 1
        shutil.move(str(s["dir"]), str(dest))
        self.session = None
        self.project = dest
        d = self.deck()
        d["nom"] = nom
        self.save_deck(d)
        self.apply_layers()
        self.add_recent("projet", dest.name, nom)
        _log.info("session importée comme projet : %s", dest)
        return dest


    def carry_assets(self, card: dict, dest_project: Path) -> int:
        """Enregistrement explicite d'une carte d'un fichier dans un projet : ses ressources (images citées, polices, dégradés)
        absentes du pack et de la bibliothèque rejoignent la couche du projet (`<projet>/ressources`)."""
        import shutil
        s = self.session
        if not s or not s.get("layer"):
            return 0
        src = Path(s["layer"])
        dest = Path(dest_project) / "ressources"
        strings = set(fichiers._walk_strings(card))
        n = 0
        for p in src.rglob("*"):
            if not p.is_file():
                continue
            rel = p.relative_to(src)
            head = rel.parts[0]
            if head == "images" and rel.relative_to("images").as_posix() not in strings:
                continue
            t = dest / rel
            if not t.exists():
                t.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, t)
                n += 1
        return n


    def _recents_valides(self) -> list[dict]:
        """Entrées bien formées de l'historique (config.json peut avoir été modifié à la main) : un type et un identifiant en texte."""
        brut = self.config().get("recents")
        return [r for r in brut if isinstance(r, dict) and isinstance(r.get("id"), str) and isinstance(r.get("type"), str)] if isinstance(brut, list) else []


    def recents(self) -> list[dict]:
        """Projets et fichiers récents du pack actif encore présents, du plus récent au plus ancien."""
        out = []
        for r in self._recents_valides():
            if r.get("pack") not in (None, "", self.pack.id if self.pack else None):
                continue
            ok = ((self.user / "PROJETS" / r["id"]).is_dir() if r.get("type") == "projet" else Path(r["id"]).is_file())
            if ok:
                out.append(r)
        return out


    def add_recent(self, kind: str, ident: str, nom: str) -> None:
        cfg = [r for r in self._recents_valides() if not (r.get("type") == kind and r.get("id") == str(ident))]
        cfg.insert(0, {"type": kind, "id": str(ident), "nom": nom, "pack": self.pack.id if self.pack else "", "date": time.strftime("%Y-%m-%d %H:%M")})
        self.set_config("recents", cfg[: self.RECENTS_MAX])


    def clear_recents(self) -> None:
        """Vide l'historique (aucun projet ni fichier n'est supprimé)."""
        self.set_config("recents", [])
