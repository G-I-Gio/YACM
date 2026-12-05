"""Bibliothèque d'éléments : des RECETTES déclaratives (un fichier JSON chacune) que l'éditeur de type transforme en éléments du type.

    yacm_engine/recettes/<id>.json      recettes du moteur (génériques)
    <pack>/recettes/<id>.json           recettes d'un pack (même identifiant : celle du pack l'emporte)

Une recette : {id, famille, nom, description, questions: [...], instances: {"{id}": instance, "{id}_sel": instance…}}.
  - `questions` : ce que l'éditeur demande (« nom » toujours en premier). Types : `texte`, `lignes` (une par ligne ; `sortie` : `options_texte` pour une liste
    déroulante de textes), `image` (un fichier ; `facultatif`, `generer: "disque"`), `images` (plusieurs fichiers ; `sortie: "options_image"` pour une image au choix),
    `collection` (une collection du pack : l'élément lit alors la liste partagée `$collections.<id>`), `autre` (nom du choix « Autre… » ajouté en fin de la liste `ajoute_a`, vide = pas de choix « Autre » ; `genre`: `texte` ou `image` ; `valeur` : valeur du choix).
  - `instances` : les éléments créés, tels qu'ils seront écrits dans le graphe du type. Dans les chaînes, `{id}` est l'identifiant choisi pour l'élément, `{nom}` son nom,
    `{ordre}` sa place dans l'onglet Contenu, `{<clé d'une question>}` la réponse (une chaîne qui est SEULEMENT `{clé}` est remplacée par la valeur, quel que soit son type).
La recette n'est qu'une fabrique : l'élément créé est copié dans le type, qui ne dépend plus d'elle."""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

IMG_EXTS = (".png", ".webp", ".jpg", ".jpeg", ".bmp")
DOSSIER_IMAGES = "PERSO"


def charger(pack) -> dict[str, dict]:
    """Toutes les recettes lisibles (moteur, puis pack), dans l'ordre : famille, nom. Un fichier illisible est ignoré."""
    out: dict[str, dict] = {}
    for base in (Path(__file__).parent / "recettes", Path(pack.dir) / "recettes" if getattr(pack, "dir", None) else None):
        if base is None or not base.is_dir():
            continue
        for f in sorted(base.glob("*.json")):
            try:
                r = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(r, dict) and r.get("id") and isinstance(r.get("instances"), dict) and r["instances"]:
                r.setdefault("questions", [])
                out[r["id"]] = r
    return dict(sorted(out.items(), key=lambda kv: (kv[1].get("famille", ""), kv[1].get("nom", ""))))


def _disque(chemin: Path) -> None:
    """Disque simple (blanc, cerclé de noir) : le fond par défaut d'une pastille."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter, QPen
    img = QImage(100, 100, QImage.Format_ARGB32)
    img.fill(0)
    q = QPainter(img)
    q.setRenderHint(QPainter.Antialiasing)
    q.setBrush(QColor("#ffffff"))
    q.setPen(QPen(QColor("#000000"), 4))
    q.drawEllipse(QRectF(3, 3, 94, 94))
    q.end()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(chemin), "PNG")


def _taille(chemin: Path, cote_max: int = 400) -> tuple[int, int]:
    """Taille d'une image ramenée à `cote_max` pixels au plus (proportions gardées) : sa zone de départ sur la carte."""
    from PySide6.QtGui import QImage
    img = QImage(str(chemin))
    w, h = (img.width(), img.height()) if not img.isNull() else (100, 100)
    k = min(1.0, cote_max / max(w, h, 1))
    return max(1, round(w * k)), max(1, round(h * k))


def _copier_image(src: str, dossier: Path, nom: str) -> str:
    s = Path(src)
    if not s.is_file() or s.suffix.lower() not in IMG_EXTS:
        raise ValueError(f"image illisible ou de format non géré : {src}")
    rel = f"{DOSSIER_IMAGES}/{nom}{s.suffix.lower()}"
    cible = dossier / "images" / rel
    cible.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(s, cible)
    return rel


def normaliser_table(t) -> dict:
    """Table propre : colonnes nommées (uniques), une ligne par clé (unique, non vide), chaque ligne portant exactement une valeur par colonne (texte).
    Lève ValueError, avec un message clair, si la table est inutilisable."""
    if not isinstance(t, dict):
        raise ValueError("la table est vide")
    cols = [str(c).strip() for c in (t.get("colonnes") or [])]
    if not cols or any(not c for c in cols):
        raise ValueError("chaque colonne de la table doit avoir un nom (au moins une colonne)")
    if len(set(cols)) != len(cols):
        raise ValueError("deux colonnes de la table portent le même nom")
    lignes, vues = [], set()
    for l in t.get("lignes") or []:
        cle = str((l or {}).get("cle", "")).strip()
        if not cle:
            raise ValueError("une ligne de la table n'a pas de clé")
        if cle in vues:
            raise ValueError(f"la clé « {cle} » est présente deux fois dans la table")
        vues.add(cle)
        vals = ["" if v is None else str(v).strip() for v in ((l or {}).get("valeurs") or [])][:len(cols)]
        lignes.append({"cle": cle, "valeurs": vals + [""] * (len(cols) - len(vals))})
    if not lignes:
        raise ValueError("la table n'a aucune ligne")
    return {"colonnes": cols, "lignes": lignes}


def preparer(rec: dict, reponses: dict, dossier: Path, iid: str, graphe: dict | None = None) -> dict:
    """Valide les réponses et les met en forme : les fichiers image sont copiés dans le dossier du type, les listes deviennent des options, la table est normalisée."""
    out = dict(reponses)
    for q in rec.get("questions", []):
        cle, genre = q["cle"], q.get("type", "texte")
        val = out.get(cle)
        if genre == "table":
            out[cle] = normaliser_table(val)
        elif genre == "element":
            if graphe is not None and val not in graphe:
                raise ValueError("choisissez l'élément qui sert de sélecteur")
        elif genre == "colonne":
            if val not in (out.get("table") or {}).get("colonnes", []):
                raise ValueError("choisissez une colonne de la table")
        elif genre == "autre":
            out[cle] = str(val or "").strip()
            continue
        elif genre == "choix":
            valides = [o[0] for o in q.get("options", [])]
            out[cle] = val if val in valides else q.get("defaut", valides[0] if valides else None)
            continue
        elif genre == "texte":
            out[cle] = (val if val is not None else q.get("defaut", "")).strip() if isinstance(val if val is not None else q.get("defaut", ""), str) else val
        elif genre == "lignes":
            _preparer_lignes(q, val, out)
        elif genre == "image":
            _preparer_image(q, val, dossier, iid, out)
        elif genre == "images":
            _preparer_images(q, val, dossier, iid, out)
    _ajouter_autres(rec, out)
    return out


def preparer_collections(rec: dict, reponses: dict, pack) -> dict:
    """Questions `collection` : la réponse (l'identifiant) devient le jeton « $collections.<id> » ; `{cle}_l` / `{cle}_h` : taille de départ d'une image de liste d'images
    (celle de la première entrée), `{cle}_hs` / `{cle}_l3` : hauteur et largeur de départ d'une rangée de trois symboles, `{cle}_id` : l'identifiant de la collection. ValueError si la collection n'existe pas dans le pack."""
    out = dict(reponses)
    for q in rec.get("questions", []):
        if q.get("type") != "collection":
            continue
        cle = q["cle"]
        col = pack.collection(out.get(cle)) if out.get(cle) else None
        if col is None:
            raise ValueError("choisissez une collection du pack")
        out[cle] = f"$collections.{col['id']}"
        premiere = next((o["image"] for o in col["entrees"] if o.get("image")), None)
        chemin = pack.abspath(premiere) if premiere else None
        out[f"{cle}_l"], out[f"{cle}_h"] = _taille(chemin) if chemin is not None and chemin.is_file() else (200, 200)
        out[f"{cle}_id"] = col["id"]                                                # l'identifiant seul (un modèle de bloc cite la collection par son identifiant)
        out[f"{cle}_hs"] = min(out[f"{cle}_h"], 80)                               # taille de départ d'une rangée de symboles : raisonnable sur une carte (l'image d'origine peut être grande)
        out[f"{cle}_l3"] = out[f"{cle}_hs"] * 3                                   # trois symboles de large
    return out


def _preparer_lignes(q: dict, val, out: dict) -> None:
    """Question `lignes` : une chaîne (une ligne = un choix) ou, pour une liste de textes, une liste de {libelle, texte} (nom affiché distinct du texte)."""
    cle = q["cle"]
    if isinstance(val, list):
        choix = [(str(x.get("libelle") or "").strip(), str(x.get("texte") or "")) for x in val if isinstance(x, dict)]
        choix = [(lib, txt if txt.strip() else lib) for lib, txt in choix if lib]
    else:
        choix = [(l.strip(), l.strip()) for l in str(val or "").splitlines() if l.strip()]
    if not choix:
        raise ValueError(f"« {q.get('libelle', cle)} » : écrivez au moins un choix")
    if q.get("sortie") != "options_texte":
        out[cle] = [lib for lib, _ in choix]
        return
    opts, pris = [], set()
    for lib, txt in choix:
        valeur = lib
        while valeur in pris:
            valeur += "_"
        pris.add(valeur)
        opts.append({"valeur": valeur, "libelle": lib, "texte": txt})
    out[cle] = opts


def _preparer_image(q: dict, val, dossier: Path, iid: str, out: dict) -> None:
    """Question `image` : copie le fichier choisi (ou génère un disque, ou rien si facultative) ; `{cle}_l` / `{cle}_h` : taille de départ de l'élément."""
    cle = q["cle"]
    if val:
        out[cle] = _copier_image(val, dossier, f"{iid}_{cle}")
    elif q.get("generer") == "disque":
        rel = f"{DOSSIER_IMAGES}/{iid}_{cle}.png"
        _disque(dossier / "images" / rel)
        out[cle] = rel
    elif q.get("facultatif"):
        out[cle] = None
    else:
        raise ValueError("choisissez un fichier image")
    if out[cle]:
        out[f"{cle}_l"], out[f"{cle}_h"] = _taille(dossier / "images" / out[cle])
    else:
        out[f"{cle}_l"] = out[f"{cle}_h"] = 100


def _preparer_images(q: dict, val, dossier: Path, iid: str, out: dict) -> None:
    """Question `images` : une option par fichier (nom affiché modifiable), zone de départ = celle de la première image."""
    cle = q["cle"]
    fichiers = [(f, None) if isinstance(f, str) else (f.get("fichier"), (f.get("nom") or "").strip() or None) for f in (val or []) if f]
    if not fichiers:
        raise ValueError("choisissez au moins une image")
    opts, pris = [], set()
    for i, (f, nom_choisi) in enumerate(fichiers, 1):
        stem = nom_choisi or Path(f).stem
        valeur, k = stem, i
        while valeur in pris:
            valeur = f"{stem}_{k}"
            k += 1
        pris.add(valeur)
        opts.append({"valeur": valeur, "libelle": stem, "image": _copier_image(f, dossier, f"{iid}_{cle}_{i}"), "pos": [0, 0]})
    out[f"{cle}_l"], out[f"{cle}_h"] = _taille(dossier / "images" / opts[0]["image"])
    out[cle] = opts if q.get("sortie") == "options_image" else [o["image"] for o in opts]


def _ajouter_autres(rec: dict, out: dict) -> None:
    """Le choix « Autre… » (question `autre` remplie) vient après les choix ordinaires de la liste `ajoute_a`."""
    for q in rec.get("questions", []):
        if q.get("type") == "autre" and out.get(q["cle"]):
            liste = out[q["ajoute_a"]]
            valeur = q.get("valeur", "libre")
            while valeur in {o.get("valeur") for o in liste}:
                valeur += "_"
            liste.append({"valeur": valeur, "libelle": out[q["cle"]], "libre": True})


def _subst(v, iid: str, rep: dict, ordre: int):
    if isinstance(v, str):
        if v == "{ordre}":
            return ordre
        if v.startswith("{") and v.endswith("}") and v[1:-1] in rep and v[1:-1] != "id":
            return copy.deepcopy(rep[v[1:-1]])
        v = v.replace("{id}", iid)
        for k, x in rep.items():
            if isinstance(x, str):
                v = v.replace("{" + k + "}", x)
        return v
    if isinstance(v, list):
        return [_subst(x, iid, rep, ordre) for x in v]
    if isinstance(v, dict):
        return {_subst(k, iid, rep, ordre) if isinstance(k, str) else k: _subst(x, iid, rep, ordre) for k, x in v.items()}
    return v


def instancier(rec: dict, iid: str, reponses: dict, ordre: int) -> dict[str, dict]:
    """{identifiant: instance} des éléments de la recette, prêts à entrer dans le graphe du type."""
    return {cle: inst for cle, inst in _subst(rec["instances"], iid, reponses, ordre).items()}
