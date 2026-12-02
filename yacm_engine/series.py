"""Séries de cartes : une carte modèle + des variables qui parcourent des valeurs (plages, listes). Aucune dépendance à Qt, aucun mot de jeu.

Ce que décide le pack :
  pack.json   "generateurs": { "<id>": {"nom", "type": "des" | "entiers" | "liste" | "libre", …} }
  types/*.json  "serie": { "nom_carte": "{numero} {partie}",
                           "variables": [ {"id", "libelle", "adresse": "instance.entree", "generateur": "<id>", "defaut": "A1-A9"} ] }

Générateurs (`type`) :
  des      {"des": 2, "faces": 6, "prefixe": "D"}      toutes les combinaisons de dés, en ordre (ex. 2 dés à 6 faces, préfixe « D »)
  entiers  {"min": 1, "max": 10, "pas": 1, "prefixe": "", "suffixe": ""}
  liste    {"valeurs": ["A", "B", …]}                  valeurs nommées, dans cet ordre
  libre    {}                                          n'importe quel texte ; seule la liste « a;b;c » est possible (pas de plage)

Saisie d'une variable : « A1-A9 » plage · « A2;A5 » liste · « A1-A3;A7 » mélange · vide = variable ignorée.
Modèles de noms (`nom_carte`, `fichier`) : « {id_variable} », « {suffixe} », et « {style} » / « {style_id} » (style de la carte modèle).
Une « ligne » du formulaire (« lot » ici) = {"nom", "suffixe", "valeurs": {variable: texte}} ; elle est ajustable (ajout / retrait). Un lot = une ligne de saisie (une valeur de saisie par variable) ; ses variables renseignées sont croisées (produit cartésien).
"""
from __future__ import annotations

import itertools
import re

MAX_CARTES = 5000          # garde-fou : une saisie qui produirait davantage est refusée


class SerieError(ValueError):
    pass


# --------------------------------------------------------------------------- générateurs
def generator_values(gen: dict | None) -> list[str] | None:
    """Valeurs ordonnées d'un générateur (None = « libre » : toute valeur est acceptée)."""
    if not gen or gen.get("type", "libre") == "libre":
        return None
    t = gen["type"]
    if t == "des":
        n, faces = int(gen.get("des", 2)), int(gen.get("faces", 6))
        if not (1 <= n <= 4 and 2 <= faces <= 9):
            raise SerieError(f"générateur de dés hors limites : {n} dé(s) à {faces} faces")
        p = str(gen.get("prefixe", ""))
        return [p + "".join(map(str, c)) for c in itertools.product(range(1, faces + 1), repeat=n)]
    if t == "entiers":
        lo, hi, step = int(gen.get("min", 1)), int(gen.get("max", 10)), int(gen.get("pas", 1) or 1)
        if step < 1 or hi < lo or (hi - lo) // step > 10000:
            raise SerieError(f"générateur d'entiers invalide : {lo}…{hi} pas {step}")
        return [f"{gen.get('prefixe', '')}{i}{gen.get('suffixe', '')}" for i in range(lo, hi + 1, step)]
    if t == "liste":
        return [str(v) for v in gen.get("valeurs", [])]
    raise SerieError(f"type de générateur inconnu : {t}")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip()).casefold()


def _with_short(idx: dict, tok: str) -> dict:
    """Ajoute la forme courte « 3 » pour une valeur « PARTIE 3 » (seulement si un seul candidat se termine par « <espace>3 »)."""
    t = _norm(tok)
    if not t or t in idx:
        return idx
    hits = [k for k in idx if k.endswith(" " + t)]
    return {**idx, t: idx[hits[0]]} if len(hits) == 1 else idx


def parse_spec(spec: str, values: list[str] | None) -> list[str]:
    """Valeurs désignées par une saisie. `values` = valeurs du générateur (None : libre). Lève SerieError si une valeur est inconnue."""
    out: list[str] = []
    for tok in (t.strip() for t in str(spec or "").split(";")):
        if not tok:
            continue
        if values is None:
            out.append(tok)
            continue
        idx = {_norm(v): i for i, v in enumerate(values)}
        if _norm(tok) not in idx:
            idx = _with_short(idx, tok)
        if _norm(tok) in idx:
            out.append(values[idx[_norm(tok)]])
            continue
        if "-" in tok:
            a, _, b = tok.partition("-")
            idx = _with_short(_with_short(idx, a), b)
            if _norm(a) in idx and _norm(b) in idx:
                i, j = idx[_norm(a)], idx[_norm(b)]
                if i > j:
                    raise SerieError(f"plage à l'envers : « {tok} »")
                out.extend(values[i:j + 1])
                continue
        sample = ", ".join(values[:4]) + (" …" if len(values) > 4 else "")
        raise SerieError(f"« {tok} » : valeur inconnue (attendu : {sample})")
    return list(dict.fromkeys(out))               # sans doublons, ordre conservé


# --------------------------------------------------------------------------- expansion
def expand(variables: list[dict], lots: list[dict], generators: dict) -> list[dict]:
    """Cartes d'une série : [{"lot": nom, "vars": {id: valeur}, "cle": "v1|v2"}], dans l'ordre des lots puis des variables.
    `variables` : celles du type ; `lots` : [{"nom": "", "valeurs": {id_variable: saisie}}]."""
    vals = {v["id"]: generator_values(generators.get(v.get("generateur"))) if v.get("generateur") else None for v in variables}
    out: list[dict] = []
    seen: set[str] = set()
    for lot in lots:
        axes = []
        for v in variables:
            spec = str((lot.get("valeurs") or {}).get(v["id"], "") or "").strip()
            if not spec:
                continue
            try:
                got = parse_spec(spec, vals[v["id"]])
            except SerieError as exc:
                raise SerieError(f"{v.get('libelle') or v['id']} : {exc}") from exc
            if got:
                axes.append((v["id"], got))
        if not axes:
            continue
        size = 1
        for _, got in axes:
            size *= len(got)
        if len(out) + size > MAX_CARTES:
            raise SerieError(f"trop de cartes (plus de {MAX_CARTES})")
        for combo in itertools.product(*[g for _, g in axes]):
            vs = {axes[i][0]: combo[i] for i in range(len(axes))}
            cle = "|".join(f"{k}={vs[k]}" for k in sorted(vs))
            if cle in seen:
                continue
            seen.add(cle)
            out.append({"lot": lot.get("nom", ""), "vars": vs, "cle": cle, "suffixe": str(lot.get("suffixe", "") or "")})
    return out


def avec_style(vs: dict, style: dict | None) -> dict:
    """Variables d'une carte + celles du style de la carte modèle (`{style}` : son nom, `{style_id}` : son identifiant) ; une variable du type garde la priorité."""
    if not style:
        return vs
    return {"style": str(style.get("nom") or style.get("id") or ""), "style_id": str(style.get("id") or ""), **vs}


def file_stem(template: str | None, vs: dict, suffixe: str = "") -> str:
    """Nom de fichier d'export d'une carte de série d'après `serie.fichier` du type (« {valeur}{suffixe} »)."""
    t = template or "{valeur}{suffixe}"
    return re.sub(r"\{(\w+)\}", lambda m: suffixe if m.group(1) == "suffixe" else str(vs.get(m.group(1), "")), t).strip()


def card_name(template: str | None, vs: dict) -> str:
    """Nom d'une carte de série d'après le modèle de nom du type (« {numero} {partie} »). Une variable absente donne un texte vide."""
    t = template or " ".join("{%s}" % k for k in vs)
    return re.sub(r"\s+", " ", re.sub(r"\{(\w+)\}", lambda m: str(vs.get(m.group(1), "")), t)).strip()
