"""Packs, code de confiance, extensions, langues : le pack actif et ce qui s'y rattache."""
from __future__ import annotations


import re
from pathlib import Path


from yacm_engine import Pack, fichiers, styles as sty
from yacm_engine import i18n
from yacm_engine.fichiers_types import types_absents
from yacm_engine.types_du_fichier import importer_types
from yacm_engine.confiance import Registre
from yacm_engine.extensions import Gestionnaire
from yacm_engine.check import check_pack
from yacm_engine.i18n import tr


from ..diagnostic import perf
from .commun import _log, read_json, write_json


class PacksMixin:
    """Packs, code de confiance, extensions, langues : le pack actif et ce qui s'y rattache."""


    # ------------------------------------------------------------------ packs
    def _migrate_overlay(self) -> None:
        """P2 : les ajouts de l'utilisateur à un pack étaient dans PACKS/<id> ; ils sont maintenant dans DONNEES/<id>."""
        base = self.user / "PACKS"
        for p in sorted(base.iterdir()) if base.is_dir() else []:
            if p.is_dir() and not (p / "pack.json").exists() and any((p / s).is_dir() for s in ("images", "styles", "degrades")):
                dest = self.user / "DONNEES" / p.name
                if not dest.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    p.rename(dest)


    @staticmethod
    def _ver_key(v) -> tuple:
        """« 0.2.10 » -> (0, 2, 10) pour comparer des versions ; non numérique -> (0,)."""
        try:
            return tuple(int(x) for x in str(v or "0").split("."))
        except ValueError:
            return (0,)


    def available_packs(self) -> dict[str, Path]:
        """{id: dossier} : packs livrés et packs installés par l'utilisateur. À id égal, la version la plus récente gagne ;
        à version égale, le pack livré (une copie installée à l'identique ne doit pas masquer les mises à jour du livré)."""
        out: dict[str, Path] = {}
        ver: dict[str, tuple] = {}
        for base in (self.root / "PACKS", self.user / "PACKS"):
            if base.is_dir():
                for p in sorted(base.iterdir()):
                    if (p / "pack.json").exists():
                        try:
                            m = read_json(p / "pack.json")
                            pid, k = m.get("id", p.name), self._ver_key(m.get("version"))
                        except Exception:
                            pid, k = p.name, (0,)
                        if not fichiers.safe_id(pid):
                            _log.warning("pack ignoré (identifiant invalide) : %s", p)
                            continue
                        if pid not in out or k > ver[pid]:
                            out[pid], ver[pid] = p, k
        return out


    def overlay_dir(self, pack_id: str) -> Path:
        d = self.user / "DONNEES" / pack_id
        for sub in ("images", "styles", "degrades", "couleurs", "mentions", "polices", "types"):
            (d / sub).mkdir(parents=True, exist_ok=True)
        return d


    def pack_infos(self) -> list[dict]:
        """Fiche de chaque pack disponible pour le sélecteur : nom, description, version, effectifs, erreurs."""
        out = []
        for pid, folder in self.available_packs().items():
            try:
                pk = Pack(folder, user=self.overlay_dir(pid), allow_code=False)
                errs = check_pack(pk)
                m = pk.manifest
                out.append({"id": pid, "dossier": folder, "nom": pk.nom, "description": m.get("description", ""),
                            "version": m.get("version", ""), "auteur": m.get("auteur", ""), "jeu": m.get("jeu", ""),
                            "format": tuple(pk.format), "types": len(pk.types), "variantes": sum(1 for st in pk.styles.values() if sty.is_variant(st)),
                            "styles": sum(1 for st in pk.styles.values() if not sty.is_variant(st)),
                            "installe_par_utilisateur": folder.parent == self.user / "PACKS", "erreurs": errs})
            except Exception as exc:
                _log.exception("exception rattrapée")
                out.append({"id": pid, "dossier": folder, "nom": pid, "description": "", "version": "", "auteur": "", "jeu": "",
                            "format": (0, 0), "types": 0, "variantes": 0, "styles": 0, "installe_par_utilisateur": True, "erreurs": [str(exc)]})
        return out


    @perf.action("ouvrir un pack")
    def open_pack(self, pack_id: str | None) -> None:
        self.serie_portee = None
        self.journal_reset()
        packs = self.available_packs()
        if pack_id not in packs:
            self.pack = None
            self.errors.append(tr("Aucun pack disponible"))
            return
        self.embedded_from = None
        self.pack = Pack(packs[pack_id], user=self.overlay_dir(pack_id), allow_code=self.code_trusted(packs[pack_id]))
        self._load_mentions()
        self._recharger_langue()
        self.errors = list(self.pack.errors)
        self.set_config("pack", pack_id)
        _log.info("pack ouvert : %s %s", pack_id, self.pack.manifest.get("version"))
        self._check_project_pack()
        self.apply_layers()


    def _check_project_pack(self) -> None:
        """Le deck ouvert doit appartenir au pack actif (un deck sans champ « pack » est accepté)."""
        if getattr(self, "project", None) is not None and (self.project / "deck.json").exists():
            try:
                want = read_json(self.project / "deck.json").get("pack")
            except Exception:
                want = None
            if want not in (None, "", self.pack.id if self.pack else None):
                self.project = None
                if self.session and self.session.get("kind") == "deck":
                    self.end_session()


    # ------------------------------------------------------------------ autorisation du code Python des packs externes
    # Les packs livrés avec l'application (dossier PACKS/ de l'application) sont de confiance. Tout autre pack qui contient des scripts
    # Python (packs installés par l'utilisateur, packs embarqués dans un fichier) ne les exécute que si l'utilisateur l'a autorisé :
    # soit pour ce pack (empreinte SHA-256 des scripts : un script modifié redemande l'autorisation), soit pour tous les packs
    # (« j'accepte les risques »). Sans autorisation le pack s'ouvre quand même, mais ses scripts ne sont jamais exécutés.
    @property
    def confiance(self) -> Registre:
        """Registre de confiance du code Python (packs et extensions) : décisions mémorisées dans la configuration."""
        if getattr(self, "_confiance", None) is None:
            self._confiance = Registre(self.config, self.set_config)
            self._confiance.migrate_legacy()
        return self._confiance


    @property
    def extensions(self) -> Gestionnaire:
        """Extensions du pack actif (`extensions/` du pack) et globales (`USERDATA/EXTENSIONS`)."""
        if getattr(self, "_extensions", None) is None:
            def sources():
                out = [("pack", self.pack.id, self.pack.dir / "extensions")] if self.pack is not None else []
                return out + [("globale", None, self.user / "EXTENSIONS")]

            def exemptions(pack_id):
                m = (self.pack.manifest if self.pack is not None and self.pack.id == pack_id else {}) or {}
                ex = m.get("extensions_exemptees")
                return ex if isinstance(ex, dict) else {}

            self._extensions = Gestionnaire(self.confiance, sources, exemptions, self.code_livre, self.user / "JOURNAUX" / "extensions")
        return self._extensions


    def code_livre(self, folder) -> bool:
        """Le dossier vient-il de l'application (donc de confiance) ?"""
        return (self.root / "PACKS").resolve() in Path(folder).resolve().parents


    def code_info(self, folder, pack_id: str | None = None) -> dict:
        """{scripts, hash, livre, id, approuve, global, change…} pour un dossier de pack."""
        folder = Path(folder)
        pid = pack_id or (read_json(folder / "pack.json").get("id") if (folder / "pack.json").exists() else folder.name)
        return self.confiance.info("pack", pid, folder, self.code_livre(folder))


    def code_trusted(self, folder, pack_id: str | None = None) -> bool:
        """Le Python de ce pack peut-il s'exécuter ? (aucun script, pack livré, autorisé pour ce pack ou pour tous)"""
        try:
            i = self.code_info(folder, pack_id)
        except Exception:
            _log.exception("exception rattrapée")
            return False
        return not i["scripts"] or i["livre"] or i["approuve"] or i["global"]


    def code_needs_decision(self) -> dict | None:
        """Infos du pack actif s'il contient du Python qu'il faut encore autoriser ou refuser (sinon None)."""
        if self.pack is None or self.pack.allow_code or getattr(self.pack, "code_refused", False):
            return None
        i = self.code_info(self.pack.dir, self.pack.id)
        return i if i["scripts"] and not (i["livre"] or i["approuve"] or i["global"]) else None


    def allow_code(self, remember_for_pack: bool = True, all_packs: bool = False) -> None:
        """Autorise le code du pack actif (et le mémorise pour ce pack / pour tous les packs externes)."""
        i = self.confiance.approve("pack", self.pack.id, self.pack.dir, tous_les_packs=all_packs, memoriser=remember_for_pack)
        self.pack.allow_code = True
        self.pack.code_refused = False
        self.pack.reload()
        _log.warning("code Python du pack %s autorisé (%d script(s)%s)", i["id"], len(i["scripts"]), ", pour tous les packs" if all_packs else "")


    def refuse_code(self) -> None:
        """Garde le pack actif sans exécuter ses scripts (jusqu'à la prochaine ouverture)."""
        self.pack.allow_code = False
        self.pack.code_refused = True


    def revoke_code_trust(self) -> None:
        """Oublie toutes les autorisations : par pack et « j'accepte les risques »."""
        self.confiance.revoke_all()
        if self.pack is not None and not self.code_trusted(self.pack.dir, self.pack.id):
            self.pack.allow_code = False
            self.pack.code_refused = False


    def install_pack(self, src, replace: bool = False) -> str:
        """Installe un pack (dossier ou zip) dans USERDATA/PACKS. Renvoie son id. FileExistsError si déjà installé et replace=False."""
        import shutil
        import tempfile
        import zipfile
        src = Path(src)
        tmpdir = None
        try:
            if src.is_file():
                tmpdir = Path(tempfile.mkdtemp())
                with zipfile.ZipFile(src) as zf:
                    fichiers.check_zip_limits(zf)
                    root = tmpdir.resolve()
                    for info in zf.infolist():
                        t = (tmpdir / info.filename).resolve()
                        if root not in t.parents and t != root:
                            raise ValueError(tr("Chemin suspect dans l'archive : {f}", f=info.filename))
                    zf.extractall(tmpdir)
                cands = [tmpdir] + [p for p in tmpdir.iterdir() if p.is_dir()]
                src = next((p for p in cands if (p / "pack.json").exists()), None)
                if src is None:
                    raise ValueError(tr("Aucun pack.json dans cette archive."))
            if not (src / "pack.json").exists():
                raise ValueError(tr("Ce dossier n'a pas de pack.json."))
            pid = read_json(src / "pack.json").get("id")
            if not pid or not re.fullmatch(r"[A-Za-z0-9_\-]+", pid):
                raise ValueError(tr("Identifiant de pack invalide : {i}", i=pid))
            dest = self.user / "PACKS" / pid
            if dest.exists():
                if not replace:
                    raise FileExistsError(pid)
                shutil.rmtree(dest)
            shutil.copytree(src, dest)
            return pid
        finally:
            if tmpdir:
                shutil.rmtree(tmpdir, ignore_errors=True)


    def export_pack(self, pack_id: str, chemin) -> Path:
        """Archive d'un pack (livré ou installé) que « Importer un pack » sait relire."""
        from yacm_engine import gestion_packs
        packs = self.available_packs()
        if pack_id not in packs:
            raise ValueError(tr("Pack inconnu : {p}", p=pack_id))
        return gestion_packs.exporter(packs[pack_id], chemin)

    def delete_pack(self, pack_id: str, avec_donnees: bool = False) -> dict:
        """Supprime un pack installé par l'utilisateur (voir `gestion_packs.supprimer`) ; `avec_donnees` : ses types, styles et collections aussi."""
        from yacm_engine import gestion_packs
        return gestion_packs.supprimer(self.root, self.user, pack_id, self.pack.id if self.pack else None, avec_donnees)


    # ------------------------------------------------------------------ pack d'un fichier ouvert
    def check_file(self, path) -> dict:
        """Lit un .yacmcard / .yacmdeck et décrit la situation du pack : {contenu, statut, installe, embarque, code}.
        statut : « installe » (même version) · « autre_version » (installé mais version différente, pack embarqué présent) ·
        « embarque » (non installé, pack embarqué) · « version_seule » (autre version installée, rien d'embarqué) ·
        « absent » (rien d'installé ni d'embarqué)."""
        data = fichiers.read(path)
        want = dict(data["pack"]) if isinstance(data.get("pack"), dict) else {}
        pid, ver = want.get("id"), want.get("version", "")
        if pid is None:
            raise ValueError(tr("Ce fichier n'indique pas le pack qui l'a fait."))
        if not fichiers.safe_id(pid):
            raise ValueError(tr("Identifiant de pack invalide dans ce fichier : {i}", i=str(pid)[:40]))
        if not fichiers.safe_version(ver or ""):
            raise ValueError(tr("Version de pack invalide dans ce fichier : {v}", v=str(ver)[:40]))
        packs = self.available_packs()
        has_emb = fichiers.has_embedded_pack(path)
        inst_ver = None
        if pid in packs:
            try:
                inst_ver = read_json(packs[pid] / "pack.json").get("version", "")
            except Exception:
                inst_ver = None
        if pid in packs and (inst_ver == ver or not ver):
            st = "installe"
        elif pid in packs:
            st = "autre_version" if has_emb else "version_seule"
        else:
            st = "embarque" if has_emb else "absent"
        absents = types_absents(path, data, packs.get(pid), self.overlay_dir(pid) / "types_perso")
        return {"contenu": data, "statut": st, "types_absents": absents, "pack_id": pid, "pack_version": ver, "pack_nom": want.get("nom", pid),
                "version_installee": inst_ver, "embarque": has_emb, "code": fichiers.embedded_has_code(path) if has_emb else False,
                "niveau": data.get("embarque", "aucun")}


    def use_file_pack(self, path, choice: str) -> None:
        """Active le pack d'un fichier : choice « installe », « types » (installe, et importe les types absents que le fichier embarque) ou « embarque » (pack extrait dans le cache, lecture seule)."""
        info = fichiers.read(path)["pack"]
        if not fichiers.safe_id(info.get("id")) or not fichiers.safe_version(info.get("version", "") or ""):
            raise ValueError(tr("Identifiant ou version de pack invalide dans ce fichier."))
        if choice in ("installe", "types"):
            absents = self.check_file(path)["types_absents"] if choice == "types" else []
            self.open_pack(info["id"])
            if absents:                                                           # le type personnel d'un autre ordinateur devient un de vos types
                importer_types(path, self.pack, absents)
                self.errors = list(self.pack.errors)
            return
        dest = self.user / ".cache" / "embarques" / f"{info['id']}-{info.get('version', '')}"
        fichiers.extract_pack(path, dest)
        over = self.user / ".cache" / "embarques" / f"{info['id']}-{info.get('version', '')}-donnees"
        for sub in ("images", "styles", "degrades", "couleurs", "mentions", "polices"):
            (over / sub).mkdir(parents=True, exist_ok=True)
        self.pack = Pack(dest, user=over, allow_code=self.code_trusted(dest, info["id"]))
        self.embedded_from = Path(path)
        self._load_mentions()
        self._recharger_langue()
        self.errors = list(self.pack.errors)
        self._check_project_pack()
        self.apply_layers()


    def install_embedded(self, replace: bool = True) -> str:
        """Installe le pack embarqué actuellement utilisé (le rend permanent)."""
        if self.embedded_from is None:
            raise ValueError("aucun pack embarqué en cours d'utilisation")
        pid = self.install_pack(self.pack.dir, replace=replace)
        self.open_pack(pid)
        return pid


    def reload(self) -> None:
        if self.pack is not None:
            self.pack.reload()
            self._load_mentions()
            self.errors = list(self.pack.errors)


    # -- accès directs au pack (noms hérités de la V3 pour l'interface)
    @property
    def types(self) -> dict:
        return self.pack.types if self.pack else {}


    @property
    def styles(self) -> dict:
        return self.pack.styles if self.pack else {}


    @property
    def degrades(self) -> dict:
        return self.pack.degrades if self.pack else {}


    @property
    def couleurs_nommees(self) -> dict:
        return self.pack.couleurs_nommees if self.pack else {}


    @property
    def classes(self) -> list[dict]:
        return sorted(self.pack.table("classes").get("classes", []), key=lambda c: c.get("ordre", 99)) if self.pack else []


    def lang_dirs(self) -> list[Path]:
        """Dossiers de traductions, par priorité croissante : application, pack (`LANG/` du pack : ses noms de types, styles, champs), utilisateur."""
        return [self.root / "DATA" / "LANG", *([self.pack.dir / "LANG"] if self.pack is not None else []), self.user / "LANG"]


    def _recharger_langue(self) -> None:
        i18n.setup(self.lang_dirs(), i18n.current())


    def config(self) -> dict:
        f = self.user / "config.json"
        try:
            cfg = read_json(f) if f.exists() else {}
        except Exception:
            return {}
        if not isinstance(cfg, dict):
            return {}
        return self._versionne(cfg, f, self.SCHEMA_CONFIG, self.ETAPES_CONFIG, "config.json") if cfg else cfg


    def set_config(self, key: str, value) -> None:
        cfg = self.config()
        cfg[key] = value
        cfg["schema"] = max(self.SCHEMA_CONFIG, cfg.get("schema", 0) if isinstance(cfg.get("schema"), int) else 0)
        write_json(self.user / "config.json", cfg)
