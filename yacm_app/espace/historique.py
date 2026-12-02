"""Journal des opérations de l'espace de travail et annulation."""
from __future__ import annotations


import contextlib
import copy
from pathlib import Path


from yacm_engine.journal import Journal, sig as _sig
from yacm_engine.i18n import tr



class HistoriqueMixin:
    """Journal des opérations de l'espace de travail et annulation."""


    # ------------------------------------------------------------------ journal de session (versions et opérations)
    def journal_reset(self) -> None:
        cfg = self.config()
        self.journal = Journal(cfg.get("historique_versions", 50), cfg.get("historique_operations", 200))


    def journal_limits(self, versions: int, operations: int) -> None:
        self.set_config("historique_versions", int(versions))
        self.set_config("historique_operations", int(operations))
        self.journal.set_limits(versions, operations)


    def _state_of(self, path: Path):
        """État d'une carte enregistrée (None si le fichier n'existe pas ou est illisible)."""
        try:
            return self.load_card(path) if Path(path).exists() else None
        except Exception:
            return None


    def _key_of(self, path) -> str | None:
        p = Path(path)
        if self.project is None or p.parent.resolve() != self.project.resolve():
            return None
        return p.name


    def journal_note(self, path, card: dict, label: str) -> None:
        """Version de départ d'une carte ouverte (si elle diffère de la dernière version connue)."""
        k = self._key_of(path)
        if k:
            self.journal.record(k, card, label)


    @contextlib.contextmanager
    def journaled(self, label: str, paths=None, kind: str = "", min_cards: int = 2):
        """Journalise ce que fait le bloc : une version par carte modifiée et, à partir de `min_cards` cartes, une opération du deck.
        `paths` = cartes concernées (None : tout le deck, y compris les cartes créées ou supprimées par le bloc)."""
        if self.project is None:
            yield
            return
        files = lambda: {f.name: f for f in (paths if paths is not None else self.card_files())}
        before_files = files()
        before = {k: self._state_of(f) for k, f in before_files.items()}
        series_before = copy.deepcopy(self.deck().get("series") or {})
        try:
            yield
        finally:
            after_files = {**before_files, **files()}
            after = {k: self._state_of(f) for k, f in after_files.items()}
            changes = {k: (before.get(k), after.get(k)) for k in after_files if _sig(before.get(k)) != _sig(after.get(k))}
            series_after = self.deck().get("series") or {}
            sd = {sid: {"avant": series_before.get(sid), "apres": copy.deepcopy(series_after.get(sid))}
                  for sid in {*series_before, *series_after} if series_before.get(sid) != series_after.get(sid)}
            if len(changes) >= min_cards or (sd and changes):
                self.journal.add_op(label, changes, sd, kind)
            else:
                for k, (a, b) in changes.items():
                    self.journal.record(k, a, label + " — état avant")
                    self.journal.record(k, b, label)


    def undo_preview(self, op_id: int, force: bool = False) -> dict:
        op = self.journal.op(op_id)
        cur = {k: self._state_of(self.project / k) for k in op["cartes"]} if op else {}
        return self.journal.plan_undo(op, cur, force) if op else {"restaurer": {}, "conserver": {}, "deja": []}


    def undo_op(self, op_id: int, force: bool = False) -> dict:
        """Annule une opération du deck : restaure les cartes restées dans l'état laissé par l'opération (toutes avec `force`).
        Les cartes modifiées depuis sont conservées. L'annulation est elle-même une opération (rien n'est perdu)."""
        op = self.journal.op(op_id)
        if op is None or self.project is None:
            raise ValueError(tr("Opération introuvable."))
        plan = self.undo_preview(op_id, force)
        before = {k: self._state_of(self.project / k) for k in plan["restaurer"]}
        for k, etat in plan["restaurer"].items():
            f = self.project / k
            if etat is None:
                if f.exists() and self._state_of(f) is None:        # carte illisible : jamais supprimée sans trace, on la met de côté
                    try:
                        f.replace(f.with_name(f.name + ".corrompu"))
                        self.avertissements.append(tr("La carte {n} était illisible : elle a été mise de côté (.corrompu).", n=k))
                    except OSError:
                        pass
                else:
                    f.unlink(missing_ok=True)
                deck = self.deck()
                deck["ordre"] = [n for n in deck["ordre"] if n != k]
                self.save_deck(deck)
            else:
                self.save_card(copy.deepcopy(etat), f)
        sd = {}
        deck = self.deck()
        series = dict(deck.get("series") or {})
        for sid, ch in (op.get("series") or {}).items():
            if series.get(sid) == ch["apres"] or force:
                if ch["avant"] is None:
                    series.pop(sid, None)
                else:
                    series[sid] = copy.deepcopy(ch["avant"])
                sd[sid] = {"avant": ch["apres"], "apres": ch["avant"]}
        if sd:
            deck["series"] = series
            self.save_deck(deck)
        after = {k: self._state_of(self.project / k) for k in plan["restaurer"]}
        self.journal.add_op(tr("Annulation : {l}", l=op["label"]), {k: (before[k], after[k]) for k in plan["restaurer"]}, sd, "annulation")
        return plan
