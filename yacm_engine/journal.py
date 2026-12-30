"""Journal de session : versions de chaque carte et opérations globales du deck (aucune dépendance à Qt ni aux fichiers).

Le journal ne garde que des états déjà écrits (cartes) : une version = l'état complet d'une carte à un instant, `None` = carte
absente du deck. Une opération globale (série, application à plusieurs cartes…) référence les versions « avant » et « après » de
chaque carte touchée. Restaurer n'efface jamais rien : la restauration est elle-même une nouvelle version / opération.
Mémoire de session uniquement ; limites réglables (versions par carte, opérations).
"""
from __future__ import annotations

import copy
import json
import time

MAX_VERSIONS = 50
MAX_OPERATIONS = 200


def sig(etat) -> str | None:
    return None if etat is None else json.dumps(etat, sort_keys=True, ensure_ascii=False, default=str)


class Journal:
    def __init__(self, max_versions: int = MAX_VERSIONS, max_ops: int = MAX_OPERATIONS):
        self.max_versions = max(2, int(max_versions))
        self.max_ops = max(1, int(max_ops))
        self.versions: dict[str, list[dict]] = {}       # clé de carte (nom du fichier) -> versions, de la plus ancienne à la plus récente
        self.ops: list[dict] = []
        self._byid: dict[int, dict] = {}
        self._n = 0

    # ------------------------------------------------------------------ versions
    def _new_id(self) -> int:
        self._n += 1
        return self._n

    def set_limits(self, max_versions: int, max_ops: int) -> None:
        self.max_versions, self.max_ops = max(2, int(max_versions)), max(1, int(max_ops))
        for k in self.versions:
            self._trim(k)
        while len(self.ops) > self.max_ops:
            self.ops.pop(0)

    def protected(self) -> set[int]:
        """Versions que la limite ne doit pas évincer : verrouillées, ou citées par une opération verrouillée."""
        ids = {v["id"] for lst in self.versions.values() for v in lst if v.get("verrou")}
        for o in self.ops:
            if o.get("verrou"):
                ids.update(i for pair in o["cartes"].values() for i in pair)
        return ids

    def _trim(self, key: str) -> None:
        """Au-delà de la limite, la plus ancienne version non protégée part ; les versions protégées ne comptent pas dans la limite."""
        lst = self.versions.get(key, [])
        prot = self.protected()
        while sum(1 for v in lst if v["id"] not in prot) > self.max_versions:
            i = next(i for i, v in enumerate(lst) if v["id"] not in prot)
            self._byid.pop(lst.pop(i)["id"], None)

    def latest(self, key: str) -> dict | None:
        lst = self.versions.get(key)
        return lst[-1] if lst else None

    def get(self, vid: int | None) -> dict | None:
        return self._byid.get(vid) if vid is not None else None

    def record(self, key: str, etat, label: str, op: int | None = None) -> dict:
        """Version de `key` (celle-ci si l'état est identique à la dernière version : rien n'est dupliqué)."""
        last = self.latest(key)
        s = sig(etat)
        if last is not None and last["sig"] == s:
            return last
        v = {"id": self._new_id(), "t": time.time(), "label": label, "etat": copy.deepcopy(etat), "sig": s, "op": op}
        self.versions.setdefault(key, []).append(v)
        self._byid[v["id"]] = v
        self._trim(key)
        return v

    def history(self, key: str) -> list[dict]:
        """Versions de la carte, de la plus récente à la plus ancienne."""
        return list(reversed(self.versions.get(key, [])))

    # ------------------------------------------------------------------ opérations
    def add_op(self, label: str, changes: dict[str, tuple], series: dict | None = None, kind: str = "", deck: dict | None = None) -> dict | None:
        """Enregistre une opération. `changes` = {clé: (état avant, état après)} ; seuls les états différents comptent."""
        real = {k: ab for k, ab in changes.items() if sig(ab[0]) != sig(ab[1])}
        if not real and not series:
            return None
        op = {"id": self._new_id(), "t": time.time(), "label": label, "kind": kind, "cartes": {}, "series": series or {}, "deck": deck or {}}
        for k, (avant, apres) in real.items():
            va = self.record(k, avant, label + " — état avant")
            vb = self.record(k, apres, label, op=op["id"])
            op["cartes"][k] = (va["id"], vb["id"])
        self.ops.append(op)
        self._trim_ops()
        return op

    def _trim_ops(self) -> None:
        while sum(1 for o in self.ops if not o.get("verrou")) > self.max_ops:
            self.ops.pop(next(i for i, o in enumerate(self.ops) if not o.get("verrou")))

    def op(self, op_id: int) -> dict | None:
        return next((o for o in self.ops if o["id"] == op_id), None)

    def history_ops(self) -> list[dict]:
        return list(reversed(self.ops))

    # ------------------------------------------------------------------ verrouiller / supprimer
    def set_lock(self, vid: int, on: bool) -> None:
        v = self.get(vid)
        if v is not None:
            v["verrou"] = bool(on)

    def set_op_lock(self, op_id: int, on: bool) -> None:
        o = self.op(op_id)
        if o is not None:
            o["verrou"] = bool(on)

    def can_delete(self, key: str, vid: int) -> bool:
        """Une version se supprime si elle n'est ni verrouillée (ni citée par une opération verrouillée) ni la plus récente."""
        v = self.get(vid)
        last = self.latest(key)
        return v is not None and (last is None or last["id"] != vid) and vid not in self.protected()

    def delete_version(self, key: str, vid: int) -> bool:
        if not self.can_delete(key, vid):
            return False
        self.versions[key] = [v for v in self.versions.get(key, []) if v["id"] != vid]
        self._byid.pop(vid, None)
        return True

    def delete_op(self, op_id: int) -> bool:
        """Retire l'opération de la liste (les versions de chaque carte restent) ; refusé si elle est verrouillée."""
        o = self.op(op_id)
        if o is None or o.get("verrou"):
            return False
        self.ops.remove(o)
        return True

    def plan_undo(self, op: dict, courants: dict[str, object], force: bool = False) -> dict:
        """Que ferait l'annulation de `op` ? `courants` = {clé: état actuel de la carte (None si absente)}.
        Renvoie {"restaurer": {clé: état}, "conserver": {clé: raison}, "deja": [clés]}."""
        out = {"restaurer": {}, "conserver": {}, "deja": []}
        for k, (ida, idb) in op["cartes"].items():
            va, vb = self.get(ida), self.get(idb)
            if va is None or vb is None:
                out["conserver"][k] = "trop ancienne"
                continue
            cur = sig(courants.get(k))
            if cur == va["sig"]:
                out["deja"].append(k)
            elif cur != vb["sig"] and not force:
                out["conserver"][k] = "modifiée depuis"
            else:
                out["restaurer"][k] = copy.deepcopy(va["etat"])
        return out
