"""Séries de cartes, et application d'un style ou de réglages à d'autres cartes."""
from __future__ import annotations


import copy
import uuid
from pathlib import Path


from yacm_engine import fichiers
from yacm_engine import series as ser
from yacm_engine import nommage
from yacm_engine import appliquer as app_
from yacm_engine.i18n import tr


from .commun import _log, slugify


class SeriesMixin:
    """Séries de cartes, et application d'un style ou de réglages à d'autres cartes."""


    # ------------------------------------------------------------------ séries de cartes
    # Une série = des cartes issues d'un même modèle (rangé dans deck.json) ; chaque ligne du formulaire (« Ligne 1 »…)
    # donne ses valeurs (D, partie). Une carte ne garde que son identité (`serie`: id, cle, vars, fichier) et la liste `ecarts` des réglages
    # propres à elle (« cette carte uniquement ») que les modifications de la série n'écrasent pas.
    def serie_def(self, type_id: str | None) -> dict | None:
        s = (self.type_of(type_id) or {}).get("serie")
        return s if isinstance(s, dict) and s.get("variables") else None


    def serie_generators(self) -> dict:
        return self.pack.manifest.get("generateurs") or {}


    def serie_lignes_defaut(self, type_id: str) -> list[dict]:
        sd = self.serie_def(type_id) or {}
        return [{"nom": r.get("nom", ""), "suffixe": r.get("suffixe", ""), "valeurs": dict(r.get("valeurs") or {})}
                for r in copy.deepcopy(sd.get("lignes") or [{"nom": "", "valeurs": {}}])]


    def serie_ligne_nouvelle(self, type_id: str, n: int) -> dict:
        """Nouvelle ligne (« Ligne 4 ») d'après `serie.ligne_nouvelle` ({n} = numéro)."""
        sd = self.serie_def(type_id) or {}
        t = sd.get("ligne_nouvelle") or {"nom": "Ligne {n}", "valeurs": {}}
        sub = lambda x: str(x).replace("{n}", str(n))
        return {"nom": sub(t.get("nom", "")), "suffixe": sub(t.get("suffixe", "")), "valeurs": {k: sub(v) for k, v in (t.get("valeurs") or {}).items()}}


    def serie_infos(self, sid: str | None) -> dict | None:
        return (self.deck().get("series") or {}).get(sid) if sid else None


    def serie_lots(self, type_id: str, lignes: list[dict]) -> list[dict]:
        """Lots du moteur d'après les lignes du formulaire. Une ligne dont aucune variable « à plage » (avec générateur) n'est renseignée
        est ignorée (comme un champ vide) ; ses autres valeurs s'ajoutent sinon."""
        sd = self.serie_def(type_id) or {}
        drive = {v["id"] for v in sd.get("variables", []) if v.get("generateur")}
        lots = []
        for r in lignes:
            vals = {k: str(v).strip() for k, v in (r.get("valeurs") or {}).items() if str(v).strip()}
            if any(k in drive for k in vals):
                lots.append({"nom": r.get("nom", ""), "suffixe": r.get("suffixe", ""), "valeurs": vals})
        return lots


    def serie_members(self, sid: str | None) -> list[tuple[Path, dict]]:
        out = []
        if sid and self.project is not None:
            for f in self.card_files():
                try:
                    c = self.load_card(f)
                except Exception:
                    continue
                if (c.get("serie") or {}).get("id") == sid:
                    out.append((f, c))
        return out


    def plan_series(self, type_id: str, sid: str | None, lignes: list[dict], card: dict | None = None) -> dict:
        """Ce que produirait la saisie : {"cartes": [{nom, vars, cle, fichier, suffixe, existe}], "orphelines": [(chemin, carte)]}
        (orphelines = cartes de la série que la saisie ne produit plus). Lève SerieError si la saisie est invalide.
        `card` : carte modèle ; son style fournit `{style}` / `{style_id}` aux modèles de noms."""
        sd = self.serie_def(type_id)
        if sd is None:
            raise ser.SerieError(tr("Ce type de carte ne déclare pas de série."))
        members = self.serie_members(sid)
        have = {c["serie"]["cle"] for _, c in members}
        style = (card or {}).get("style_origine")
        items = [{"nom": ser.card_name(sd.get("nom_carte"), ser.avec_style(x["vars"], style)), "vars": x["vars"], "cle": x["cle"], "suffixe": x.get("suffixe", ""),
                  "fichier": ser.file_stem(sd.get("fichier"), ser.avec_style(x["vars"], style), x.get("suffixe", "")), "existe": x["cle"] in have}
                 for x in ser.expand(sd["variables"], self.serie_lots(type_id, lignes), self.serie_generators())]
        keep = {x["cle"] for x in items}
        return {"cartes": items, "orphelines": [(f, c) for f, c in members if c["serie"]["cle"] not in keep]}


    def _modele_of(self, card: dict, sd: dict) -> dict:
        m = copy.deepcopy(card)
        m.pop("serie", None)
        m.pop("nom", None)                           # le nom et l'identifiant sont propres à chaque carte : le modèle de série n'en porte pas
        m.pop("id", None)
        for v in sd["variables"]:
            for a in (v["adresse"], v.get("actif")):
                if a:
                    (m.get("valeurs") or {}).pop(a, None)
        return m


    def _series_card(self, modele: dict, sd: dict, sid: str, item: dict) -> dict:
        c = copy.deepcopy(modele)
        c["id"] = nommage.nouvel_id()
        if item.get("nom"):
            c["nom"] = item["nom"]                   # une carte de série est nommée comme son fichier l'était (ex. « A1 »)
        for v in sd["variables"]:
            if v["id"] in item["vars"]:
                self.setval(c, v["adresse"], item["vars"][v["id"]])
            if v.get("actif"):                       # élément facultatif : affiché seulement si la variable est renseignée
                self.setval(c, v["actif"], v["id"] in item["vars"])
        c["serie"] = {"id": sid, "cle": item["cle"], "vars": dict(item["vars"]), "fichier": item["fichier"], "suffixe": item["suffixe"], "ecarts": []}
        return c


    def generate_series(self, card: dict, lignes: list[dict], nom: str = "", orphelines: str = "conserver") -> dict:
        """Crée / complète la série dans le deck ouvert. `card` = la carte courante : modèle d'une nouvelle série, ou membre d'une série
        existante (dont le modèle enregistré est alors utilisé). Les cartes déjà présentes sont laissées telles quelles ;
        `orphelines` : « conserver » (la carte reste, détachée de la série) | « regenerer » (la carte est supprimée)."""
        if self.project is None:
            raise ValueError(tr("Aucun deck ouvert."))
        with self.journaled(tr("Génération de série"), None, "serie", min_cards=1):
            return self._generate_series(card, lignes, nom, orphelines)


    def _generate_series(self, card: dict, lignes: list[dict], nom: str = "", orphelines: str = "conserver") -> dict:
        type_id = card.get("type")
        sd = self.serie_def(type_id)
        sid = (card.get("serie") or {}).get("id") if self.serie_infos((card.get("serie") or {}).get("id")) else None
        sid = sid or uuid.uuid4().hex[:8]
        plan = self.plan_series(type_id, sid, lignes, card)
        deck = self.deck()
        info = (deck.get("series") or {}).get(sid) or {}
        modele = info.get("modele") or self._modele_of(card, sd)
        ordre = [f.name for f in self.card_files()]
        res = {"serie": sid, "creees": 0, "ignorees": 0, "conservees": 0, "supprimees": 0}
        taken: set[str] = set()
        for item in plan["cartes"]:
            if item["existe"]:
                res["ignorees"] += 1
                continue
            path = self.unique_card_path(slugify(item["nom"]) or "carte", taken)
            taken.add(path.name)
            fichiers.write_card(path, self._series_card(modele, sd, sid, item), self.pack, "aucun")
            ordre.append(path.name)
            res["creees"] += 1
        for f, c in plan["orphelines"]:
            if orphelines == "regenerer":
                try:
                    f.unlink()
                    res["supprimees"] += 1
                except OSError:
                    pass
            else:
                c.pop("serie", None)
                fichiers.write_card(f, c, self.pack, "aucun")
                res["conservees"] += 1
        deck["ordre"] = [n for n in dict.fromkeys(ordre) if (self.project / n).exists()]
        series = dict(deck.get("series") or {})
        series[sid] = {"nom": nom or info.get("nom") or sd.get("nom") or tr("Série"), "type": type_id, "lignes": lignes, "modele": modele}
        deck["series"] = series
        self.save_deck(deck)
        _log.info("série %s : %s", sid, res)
        return res


    # -- modifications d'une carte de série
    @staticmethod
    def _field_get(card: dict, key: str):
        kind, _, name = key.partition(":")
        if kind == "valeurs":
            return (card.get("valeurs") or {}).get(name, "\0absent")
        if kind == "etats":
            return (card.get("etats") or {}).get(name, "\0absent")
        return card.get(kind)


    @staticmethod
    def _field_set(card: dict, key: str, value) -> None:
        kind, _, name = key.partition(":")
        if kind in ("valeurs", "etats"):
            d = card.setdefault(kind, {})
            if isinstance(value, str) and value == "\0absent":
                d.pop(name, None)
            else:
                d[name] = copy.deepcopy(value)
        else:
            card[kind] = copy.deepcopy(value)


    def series_changes(self, old: dict, new: dict) -> list[str]:
        """Réglages modifiés entre deux états d'une carte de série, sans ceux propres à chaque carte (variables : D, partie…)."""
        sd = self.serie_def(new.get("type")) or {}
        own = {a for v in sd.get("variables", []) for a in (v["adresse"], v.get("actif")) if a}
        keys = [f"valeurs:{a}" for a in {*(old.get("valeurs") or {}), *(new.get("valeurs") or {})} if a not in own]
        keys += [f"etats:{k}" for k in {*(old.get("etats") or {}), *(new.get("etats") or {})}]
        keys += ["objets", "verrous", "ordre"]
        return sorted(k for k in keys if self._field_get(old, k) != self._field_get(new, k))


    def save_series_edit(self, card: dict, path: Path, changes: list[str], portee: str) -> int:
        """Enregistre `card` (membre d'une série) : portee « toutes » = les changements gagnent le modèle et toutes les autres cartes
        (sauf celles qui ont leur propre réglage) ; « seule » = ils restent propres à cette carte. Renvoie le nombre d'autres cartes mises à jour."""
        meta = card.setdefault("serie", {})
        paths = [Path(path)] + [f for f, _ in self.serie_members(meta.get("id")) if f.resolve() != Path(path).resolve()] if portee == "toutes" else [Path(path)]
        with self.journaled(tr("Série : modification appliquée à toutes les cartes") if portee == "toutes" else tr("Enregistrement (cette carte uniquement)"),
                            paths, "serie"):
            return self._save_series_edit(card, path, changes, portee)


    def _save_series_edit(self, card: dict, path: Path, changes: list[str], portee: str) -> int:
        meta = card.setdefault("serie", {})
        ecarts = set(meta.get("ecarts") or [])
        n = 0
        if portee == "toutes":
            deck = self.deck()
            info = (deck.get("series") or {}).get(meta.get("id"))
            if info is not None:
                for k in changes:
                    self._field_set(info["modele"], k, self._field_get(card, k))
                self.save_deck(deck)
            for f, c in self.serie_members(meta.get("id")):
                if f.resolve() == Path(path).resolve():
                    continue
                mine = set((c.get("serie") or {}).get("ecarts") or [])
                todo = [k for k in changes if k not in mine]
                if todo:
                    for k in todo:
                        self._field_set(c, k, self._field_get(card, k))
                    fichiers.write_card(f, c, self.pack, "aucun")
                    n += 1
            ecarts -= set(changes)
        else:
            ecarts |= set(changes)
        meta["ecarts"] = sorted(ecarts)
        self.save_card(card, path)
        return n


    def realign_series_card(self, card: dict) -> dict:
        """Carte remise en conformité avec le modèle de sa série (ses réglages propres sont perdus ; D et partie sont conservés)."""
        meta = card.get("serie") or {}
        info = self.serie_infos(meta.get("id"))
        sd = self.serie_def(card.get("type"))
        if not info or sd is None:
            raise ValueError(tr("Cette carte ne fait pas partie d'une série."))
        item = {"vars": meta["vars"], "cle": meta["cle"], "fichier": meta.get("fichier", ""), "suffixe": meta.get("suffixe", "")}
        return self._series_card(info["modele"], sd, meta["id"], item)


    # ------------------------------------------------------------------ appliquer des réglages à d'autres cartes
    def apply_candidates(self, source: dict, baseline: dict | None) -> list[dict]:
        sd = self.serie_def(source.get("type")) or {}
        own = {a for v in sd.get("variables", []) for a in (v["adresse"], v.get("actif")) if a}
        return app_.candidates(self.pack, source, baseline, own)


    def apply_plan(self, source: dict, keys: list[str], paths, overwrite_ecarts: bool = False, as_series: bool = False,
                   replace_objects: bool = False, cache: dict | None = None) -> dict:
        """Ce que ferait l'application (sans rien écrire) : {chemin: {"cles": [...], "protegees": [...]}} pour chaque carte concernée."""
        out = {}
        for f in paths:
            try:
                c = cache[f] if cache is not None and f in cache else self.load_card(f)
            except Exception:
                continue
            ecarts = set((c.get("serie") or {}).get("ecarts") or []) if (c.get("serie") or {}).get("id") else set()
            ok, prot = [], []
            liens = {o.get("lien") for o in source.get("objets") or [] if o.get("lien")}
            extra = replace_objects and any(x.get("lien") not in liens for x in c.get("objets") or [])
            for k in keys:
                if not (app_.effective(self.pack, source, c, k) or (extra and k.startswith("objet:") and app_.applicable(self.pack, source, c, k))):
                    continue
                if app_.series_key(k) in ecarts and not overwrite_ecarts:
                    prot.append(k)
                else:
                    ok.append(k)
            out[f] = {"cles": ok, "protegees": prot, "type": c.get("type"), "nom": self.card_title(c)}
        return out


    def apply_to_cards(self, source: dict, source_path, keys: list[str], paths, label: str = "", overwrite_ecarts: bool = False,
                       replace_objects: bool = False, as_series: bool = False) -> dict:
        """Applique les réglages `keys` de `source` aux cartes `paths` : la carte source est enregistrée, l'opération est journalisée.
        as_series : les réglages deviennent ceux de la série (modèle et cartes, pas d'écart) ; sinon une carte de série qui les reçoit
        les garde comme réglages propres (◆)."""
        if self.project is None:
            raise ValueError(tr("Aucun deck ouvert."))
        source_path = Path(source_path)
        paths = [Path(p) for p in paths if Path(p).resolve() != source_path.resolve()]
        app_.ensure_liens(source, keys)
        report = {"modifiees": [], "protegees": [], "ignorees": [], "operation": None}
        last0 = self.journal.ops[-1]["id"] if self.journal.ops else None
        with self.journaled(label or tr("Appliquer à d'autres cartes"), [source_path] + paths, "appliquer", min_cards=1):
            meta = source.get("serie") or {}
            if meta.get("id"):
                eg = set(meta.get("ecarts") or [])
                sk = {app_.series_key(k) for k in keys}
                meta["ecarts"] = sorted(eg - sk) if as_series else sorted(eg)
            self.save_card(source, source_path)
            deck = self.deck() if as_series else None
            info = ((deck.get("series") or {}).get(meta.get("id")) if deck and meta.get("id") else None)
            if as_series and info is not None:
                for k in keys:
                    kind = k.partition(":")[0]
                    if kind in ("valeurs", "etats"):
                        self._field_set(info["modele"], k, self._field_get(source, k))
                    elif k in ("ordre", "verrous"):
                        self._field_set(info["modele"], k, self._field_get(source, k))
                    elif kind == "objet":
                        info["modele"]["objets"] = copy.deepcopy(source.get("objets") or [])
                self.save_deck(deck)
            plan = self.apply_plan(source, keys, paths, overwrite_ecarts, as_series, replace_objects)
            for f, pl in plan.items():
                c = self.load_card(f)
                todo = pl["cles"]
                if todo:
                    done = app_.apply_keys(self.pack, source, c, todo, replace_objects)
                    m = c.get("serie") or {}
                    if m.get("id") and done:
                        eg = set(m.get("ecarts") or [])
                        sk = {app_.series_key(k) for k in done}
                        m["ecarts"] = sorted(eg - sk) if as_series else sorted(eg | sk)
                    if done:
                        fichiers.write_card(f, c, self.pack, "aucun")
                        report["modifiees"].append(f.name)
                    else:
                        report["ignorees"].append(f.name)
                elif not pl["protegees"]:
                    report["ignorees"].append(f.name)
                for k in pl["protegees"]:
                    report["protegees"].append((f.name, k))
        if self.journal.ops and self.journal.ops[-1]["id"] != last0 and self.journal.ops[-1]["kind"] == "appliquer":
            report["operation"] = self.journal.ops[-1]["id"]
        return report
