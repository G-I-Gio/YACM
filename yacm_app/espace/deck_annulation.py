"""Ce que le deck garde d'une carte en dehors de son fichier (rang dans l'ordre, quantité d'impression), pour que l'annulation d'une suppression la remette exactement où elle était."""
from __future__ import annotations

import copy


def instantane(deck: dict) -> dict:
    """{"ordre": [noms], "quantites": {nom: n}} du deck, tels qu'écrits dans deck.json."""
    ordre = deck.get("ordre")
    quant = (deck.get("impression") or {}).get("quantites") if isinstance(deck.get("impression"), dict) else None
    return {"ordre": [n for n in ordre if isinstance(n, str)] if isinstance(ordre, list) else [],
            "quantites": {k: v for k, v in quant.items() if isinstance(k, str)} if isinstance(quant, dict) else {}}


def difference(avant: dict, apres: dict) -> dict | None:
    """{"avant": …, "apres": …} (deux instantanés) quand l'ordre ou les quantités ont changé, sinon None."""
    return None if avant == apres else {"avant": copy.deepcopy(avant), "apres": copy.deepcopy(apres)}


def remettre(deck: dict, meta: dict, noms) -> dict:
    """Copie de `deck` où les cartes `noms` (recréées par une annulation) reprennent leur quantité d'avant et leur rang d'avant : juste après la carte qui les précédait
    et qui est toujours là (au début s'il n'y en a plus). Les autres cartes et les réglages faits depuis ne bougent pas."""
    noms = set(noms)
    avant = meta["avant"]
    out = copy.deepcopy(deck)
    ordre = [n for n in out.get("ordre", []) if isinstance(n, str) and n not in noms]
    for n in (x for x in avant["ordre"] if x in noms):
        i = avant["ordre"].index(n)
        pred = next((p for p in reversed(avant["ordre"][:i]) if p in ordre), None)
        ordre.insert(0 if pred is None else ordre.index(pred) + 1, n)
    out["ordre"] = ordre + [n for n in sorted(noms) if n not in ordre]
    retrouvees = {n: q for n, q in avant["quantites"].items() if n in noms}
    if retrouvees:
        imp = out["impression"] if isinstance(out.get("impression"), dict) else {}
        out["impression"] = {**imp, "quantites": {**(imp.get("quantites") if isinstance(imp.get("quantites"), dict) else {}), **retrouvees}}
    return out
