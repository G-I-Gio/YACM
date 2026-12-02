"""Couverture des traductions : ce qui est à traduire (interface, noms du pack, textes imprimés sur les cartes) et ce qui l'est déjà, par langue.

Trois sections, trois fichiers :
- interface : `tr("texte français")` dans le code  →  `textes` de DATA/LANG/<code>.json (et du pack, pour ses propres noms) ;
- pack      : noms, libellés et descriptions des fichiers JSON du pack  →  `textes` de PACKS/<pack>/LANG/<code>.json ;
- cartes    : textes imprimés sur les cartes (graphes des types, valeurs des styles, défauts des nœuds)  →  `cartes` de PACKS/<pack>/LANG/<code>.json.

Usage : `python tools/langues.py [code] [--manquants] [--pack ID] [--releve fichier.jsonl]` (le relevé s'obtient en lançant les tests avec YACM_TR_AUDIT=fichier). Sans code : toutes les langues trouvées. Sert aussi au test `tests/test_langues.py`
(cliquet : aucun nouveau texte visible hors de `tr()`, aucune traduction orpheline)."""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIERS_CODE = ("yacm_engine", "yacm_app", "PACKS")
# appels qui affichent leur texte à l'écran : une chaîne littérale passée là sans `tr()` n'est jamais traduite
PUITS = {"QLabel", "QPushButton", "QCheckBox", "QRadioButton", "QGroupBox", "QAction", "QMenu", "setText", "setToolTip", "setStatusTip", "setWindowTitle",
         "setPlaceholderText", "setTitle", "addAction", "addMenu", "addItem", "addRow", "addTab", "setLabelText", "information", "warning", "critical",
         "question", "getText", "getItem", "_flash", "setButtonText", "QProgressDialog", "QTreeWidgetItem", "QTableWidgetItem", "setHeaderLabels",
         "setHorizontalHeaderLabels", "setVerticalHeaderLabels", "addButton", "setInformativeText", "setItemText", "insertItem", "setTabText", "setSuffix",
         "setPrefix", "setSpecialValueText", "QToolButton", "QGroupBox"}
CLES_JSON_PACK = {"nom", "libelle", "description", "groupe", "indice", "aide", "label"}
CLES_IGNOREES = {"image", "images", "police", "peinture", "couleur", "couleurs", "fichier", "noeud", "type", "widget", "categorie", "expose", "cle", "lien",
                 "ui", "id", "api", "etat", "section", "menu", "champ_titre", "pile", "valeurs_style", "variante", "famille", "perso", "calque", "rotation",
                 "lie", "format", "pos", "zone", "taille", "classes", "affichage", "mode"}
RE_TEXTE = re.compile(r"[A-Za-zÀ-ÿ]{2,}")
RE_TECHNIQUE = re.compile(r"^(\$|#|.+\.(png|jpg|jpeg|webp|ttf|json)$|[a-z0-9_\.]+$)")
POLICES = {"arial", "arialblack", "garamond", "caslonantique", "casablancaantique", "ariblk"}
JOURNAUX = {"_log", "log", "logging", "logger"}
LISTES_MESSAGES = {"errors", "warnings", "erreurs", "avertissements", "avert", "problemes", "msgs", "messages", "remarques"}      # `liste.append("texte")` : messages montrés à l'utilisateur


def _est_texte(s: str) -> bool:
    return bool(RE_TEXTE.search(s)) and not RE_TECHNIQUE.match(s.strip()) and re.sub(r"[\s\-_]", "", s).lower() not in POLICES


# ---------------------------------------------------------------- interface (code Python)
def _fichiers_code() -> list[Path]:
    out = []
    for d in DOSSIERS_CODE:
        out += sorted((RACINE / d).rglob("*.py"))
    return [f for f in out if "__pycache__" not in f.parts]


def _nom_appel(n: ast.Call) -> str | None:
    return getattr(n.func, "id", getattr(n.func, "attr", None))


def _litteral(a: ast.AST) -> str | None:
    """Texte d'un littéral ou d'une f-string (les parties variables deviennent « {} »), sinon None."""
    if isinstance(a, ast.Constant) and isinstance(a.value, str):
        return a.value
    if isinstance(a, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in a.values)
    return None


def _message_liste(n: ast.Call) -> bool:
    """`rep.warnings.append("…")`, `errors.append("…")` : un message que l'application affichera."""
    f = n.func
    if not (isinstance(f, ast.Attribute) and f.attr == "append"):
        return False
    r = f.value
    return (isinstance(r, ast.Attribute) and r.attr in LISTES_MESSAGES) or (isinstance(r, ast.Name) and r.id in LISTES_MESSAGES)


def _journal(n: ast.Call) -> bool:
    """Appel d'un journal (`_log.warning(...)`) : texte pour le développeur, pas pour l'utilisateur."""
    return isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id in JOURNAUX


def _appel(n: ast.Call, rel: str, cles: set, dyn: list, nus: dict) -> None:
    """Classe un appel : `tr()` / `N_()` (clé ou appel dynamique) ou affichage direct d'un texte littéral."""
    if _nom_appel(n) in ("tr", "N_") and n.args:
        a = n.args[0]
        if isinstance(a, ast.Constant) and isinstance(a.value, str):
            cles.add(a.value)
        else:
            dyn.append(f"{rel}:{n.lineno}")
    elif (_nom_appel(n) in PUITS or _message_liste(n)) and not _journal(n):
        vus = (_litteral(x) for a in n.args for x in (a.elts if isinstance(a, (ast.List, ast.Tuple)) else [a]))
        nus.setdefault(rel, []).extend(t for t in vus if t and _est_texte(t) and len(t) > 2)


def _scanner(arbre: ast.AST, rel: str, cles: set, dyn: list, nus: dict) -> None:
    """Range les `tr()` / `N_()`, les appels dynamiques et les textes visibles hors `tr()` d'un fichier dans `cles`, `dyn` et `nus`."""
    for n in ast.walk(arbre):
        if isinstance(n, ast.Call):
            _appel(n, rel, cles, dyn, nus)
    if not nus.get(rel, True):
        del nus[rel]


def textes_interface() -> dict:
    """{"cles": {texte}, "dynamiques": ["fichier:ligne"], "nus": {fichier: [texte]}} : textes déclarés par `tr()` / `N_()`, appels dont l'argument n'est pas un
    littéral, et littéraux visibles passés tels quels à un widget ou un message (jamais traduits)."""
    cles, dyn, nus = set(), [], {}
    for f in _fichiers_code():
        try:
            arbre = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, OSError):
            continue
        _scanner(arbre, f.relative_to(RACINE).as_posix(), cles, dyn, nus)
    return {"cles": cles, "dynamiques": dyn, "nus": nus}


# ---------------------------------------------------------------- pack (JSON)
def _json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _chaines(o, cles_ok=None, cle=""):
    """Chaînes d'un JSON : si `cles_ok`, seulement celles dont la clé est dans cet ensemble ; sinon toutes, sauf celles des clés techniques."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k not in CLES_IGNOREES:
                yield from _chaines(v, cles_ok, k)
    elif isinstance(o, list):
        for v in o:
            yield from _chaines(v, cles_ok, cle)
    elif isinstance(o, str) and (cles_ok is None or cle in cles_ok) and _est_texte(o):
        yield o


def _json_du_pack(pack: Path, sous: tuple[str, ...]):
    for s in sous:
        for p in sorted((pack / s).rglob("*.json")) if (pack / s).is_dir() else []:
            if "LANG" not in p.parts:
                obj = _json(p)
                if obj is not None:
                    yield s, obj


def textes_pack(pack: Path) -> set[str]:
    """Noms, libellés et descriptions que le pack montre dans l'interface."""
    out = set(_chaines(_json(pack / "pack.json") or {}, CLES_JSON_PACK))
    for _, obj in _json_du_pack(pack, ("types", "styles", "degrades", "tables", "mentions", "recettes", "noeuds", "extensions")):
        out |= set(_chaines(obj, CLES_JSON_PACK))
    return out


def textes_cartes(pack: Path) -> set[str]:
    """Candidats aux textes imprimés sur les cartes : entrées des graphes de types, valeurs de styles, défauts des nœuds (tout texte hors nom/libellé/description)."""
    out: set[str] = set()
    for sous, obj in _json_du_pack(pack, ("types", "styles", "noeuds")):
        if sous == "types":
            parties = [obj.get("graphe") or {}]
        elif sous == "styles":
            parties = [obj.get("valeurs") or {}]
        else:
            parties = [{k: v.get("defaut") for k, v in (obj.get("entrees") or {}).items() if isinstance(v, dict)}]
        for p in parties:
            out |= {s for s in _chaines(_sans_noms(p)) if len(s) > 1}
    return out | _cles_classes(pack)


def _cles_classes(pack: Path) -> set[str]:
    """Clés « classe.nom.<id> » / « classe.initiale.<id> » : noms et initiales des classes de `tables/classes.json`, imprimés par les restrictions de classe."""
    obj = _json(Path(pack) / "tables" / "classes.json") or {}
    return {f"classe.{c}.{k['id']}" for k in obj.get("classes") or [] for c in ("nom", "initiale")}


def _sans_noms(o):
    """Copie sans les clés `nom`, `libelle`, `description` (textes d'interface, pas de carte)."""
    if isinstance(o, dict):
        return {k: _sans_noms(v) for k, v in o.items() if k not in CLES_JSON_PACK}
    if isinstance(o, list):
        return [_sans_noms(v) for v in o]
    return o


# ---------------------------------------------------------------- couverture
def _section(fichiers: list[Path], section: str) -> dict[str, str]:
    t: dict[str, str] = {}
    for f in fichiers:
        t.update({k: v for k, v in ((_json(f) or {}).get(section) or {}).items() if isinstance(v, str) and v})
    return t


def langues_trouvees(pack: Path) -> list[str]:
    codes = {p.stem for d in (RACINE / "DATA" / "LANG", pack / "LANG") if d.is_dir() for p in d.glob("*.json")}
    return sorted(codes - {"fr"})


def releve(chemin: str | Path) -> set[str]:
    """Textes réellement demandés à tr() pendant une exécution (voir `YACM_TR_AUDIT` dans i18n.py) : un JSON par ligne."""
    out: set[str] = set()
    for ligne in Path(chemin).read_text(encoding="utf-8").splitlines():
        out |= set(json.loads(ligne))
    return out


def couverture(code: str, pack: Path, interface: dict | None = None, vus: set[str] | None = None) -> dict:
    """{section: {"total", "traduits", "manquants": [...], "orphelins": [...]}} pour la langue `code`. `vus` : textes relevés à l'exécution (comptés comme attendus
    pour l'interface, ce qui couvre les `tr(variable)` ; sans eux, les traductions de textes dynamiques passent pour orphelines)."""
    itf = dict(interface or textes_interface())
    itf["cles"] = itf["cles"] | (vus or set())
    f_app, f_pack = RACINE / "DATA" / "LANG" / f"{code}.json", pack / "LANG" / f"{code}.json"
    tr_app, tr_pack, tr_cartes = _section([f_app], "textes"), _section([f_pack], "textes"), _section([f_pack], "cartes")
    pk = textes_pack(pack)
    cartes = textes_cartes(pack)
    attendu = {"interface": itf["cles"] - pk, "pack": pk, "cartes": cartes}
    fournis = {"interface": {**tr_app, **tr_pack}, "pack": {**tr_app, **tr_pack}, "cartes": tr_cartes}
    res = {}
    for nom, ens in attendu.items():
        manque = sorted(k for k in ens if k not in fournis[nom])
        res[nom] = {"total": len(ens), "traduits": len(ens) - len(manque), "manquants": manque,
                    "orphelins": sorted(k for k in fournis[nom] if k not in ens and k not in itf["cles"] | pk | cartes and not (pack / "images" / k).is_file())}   # une image traduite (« FONDS/x.png » → « FONDS/x.en.png ») n'est pas un orphelin
    return res


def rapport(code: str, pack: Path, detail: bool = False, vus: set[str] | None = None) -> str:
    cov = couverture(code, pack, None, vus)
    lignes = [f"Langue « {code} » :"]
    for nom, c in cov.items():
        pct = 100 * c["traduits"] / c["total"] if c["total"] else 100
        lignes.append(f"  {nom:<10} {c['traduits']:>4} / {c['total']:<4} ({pct:3.0f} %)   orphelins : {len(c['orphelins'])}")
        if detail:
            lignes += [f"      manque : {m!r}" for m in c["manquants"]]
    return "\n".join(lignes)


BASE = RACINE / "tests" / "langues_base.json"


def mesure_base(itf: dict) -> dict:
    """Ce que le cliquet surveille : textes visibles hors `tr()` par fichier, et nombre d'appels `tr(variable)`."""
    return {"nus": {f: len(v) for f, v in sorted(itf["nus"].items())}, "dynamiques": len(itf["dynamiques"])}


def verifier(itf: dict | None = None) -> list[str]:
    """Violations du cliquet : un fichier qui gagne des textes visibles hors `tr()` (ou en reçoit pour la première fois), plus d'appels `tr(variable)`."""
    mes, base = mesure_base(itf or textes_interface()), _json(BASE) or {"nus": {}, "dynamiques": 0}
    pb = [f"{f} : {n} texte(s) visible(s) hors tr() (base : {base['nus'].get(f, 0)}). Entourer le texte de tr(\"…\")." for f, n in mes["nus"].items() if n > base["nus"].get(f, 0)]
    if mes["dynamiques"] > base["dynamiques"]:
        pb.append(f"{mes['dynamiques']} appels tr(variable) (base : {base['dynamiques']}) : déclarer les textes avec N_(\"…\").")
    return pb


def main(argv: list[str]) -> int:
    if "--ecrire" in argv:
        mes = mesure_base(textes_interface())
        BASE.write_text(json.dumps(mes, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
        print(f"Base écrite : {sum(mes['nus'].values())} textes hors tr(), {mes['dynamiques']} appels dynamiques.")
        return 0
    detail = "--manquants" in argv
    vus = releve(argv[argv.index("--releve") + 1]) if "--releve" in argv else None
    ident = argv[argv.index("--pack") + 1] if "--pack" in argv else "warhammer_quest"
    pack = RACINE / "PACKS" / ident
    codes = [a for a in argv if not a.startswith("--") and a not in (ident, argv[argv.index("--releve") + 1] if "--releve" in argv else None)] or langues_trouvees(pack)
    itf = textes_interface()
    print(f"Interface : {len(itf['cles'])} textes par tr(), {len(itf['dynamiques'])} appels dynamiques, "
          f"{sum(len(v) for v in itf['nus'].values())} textes visibles hors tr() dans {len(itf['nus'])} fichiers.")
    for c in codes:
        print(rapport(c, pack, detail, vus))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
