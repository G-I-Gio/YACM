"""Réglage d'un élément d'un type personnel (nom, état, liste de choix, ordre des champs…)."""
from __future__ import annotations

import re
from pathlib import Path

from ..collections_pack import ecrire_jeton
from .blocs import regler_blocs
from .fichiers import _nom_image_libre
from .modification import modifier_type
from .lecture import _aide, _choix_de, choix_de, libelles_element, selecteurs_possibles
from .ordre import auxiliaires_de, placer_avant


def _nom(m, r):
    nom = r["nom"].strip()
    m.g[r["iid"]]["nom"] = nom
    for a in auxiliaires_de(m.g, r["iid"]):                   # les éléments de service portent le nom de l'élément (c'est le titre de leur champ), avec leur suffixe « (table)… »
        suffixe = re.search(r" \([^()]*\)$", m.g[a].get("nom") or "")
        m.g[a]["nom"] = nom + (suffixe.group(0) if suffixe else "")


def _fixe(m, r):
    liste = [c for c in ("contenu", "style", "calque") if c in r["fixe"]]
    for x in {r["iid"]} | auxiliaires_de(m.g, r["iid"]):          # l'élément de service (la liste d'un texte prédéfini…) porte aussi des champs
        if liste:
            m.g[x]["fixe"] = liste
        else:
            m.g[x].pop("fixe", None)


def _table_lue(m, iid):
    tab = _aide(m.g, iid, "_tab", "table_valeur")
    if tab is None:
        raise ValueError("cet élément ne lit pas de table")
    return tab


def _selecteur(m, r):
    iid, sel = r["iid"], r["selecteur"]
    tab = _table_lue(m, iid)
    if sel not in {i for i, _ in selecteurs_possibles(m.pack, m.type_id, iid)}:
        raise ValueError("cet élément ne peut pas servir de sélecteur ici (il lit déjà cet élément, ou n'a pas de texte)")
    m.g[tab].setdefault("entrees", {})["cle"] = {"lien": [sel, "texte"]}
    pile = list(m.typ.get("pile") or list(m.g))
    if sel in pile and tab in pile:
        m.typ["pile"] = placer_avant(m.g, pile, sel, tab)            # le sélecteur (et ce qu'il lit) est évalué avant la table


def _table(m, r):
    from .. import recettes as rc
    tab = _table_lue(m, r["iid"])
    ent = m.g[tab].setdefault("entrees", {})
    if r.get("table") is not None:
        ent["table"] = rc.normaliser_table(r["table"])
    if r.get("colonne") is not None:
        ent["colonne"] = r["colonne"]
    if ent.get("colonne") and ent["colonne"] not in ent["table"]["colonnes"]:
        raise ValueError(f"la colonne « {ent['colonne']} » n'existe plus dans la table : choisissez une colonne")
    saisie = r.get("saisie")
    if saisie is not None:
        if saisie not in ("libre", "liste", "numerique"):
            raise ValueError("saisie inconnue")
        if saisie == "libre":
            m.g[tab].pop("saisie", None)
        else:
            m.g[tab]["saisie"] = saisie


def _choix_modifiable(m, r) -> dict:
    """Les choix de l'élément ; refus si l'élément n'en a pas, ou si sa liste vient d'une collection (on modifie alors la collection, pas l'élément)."""
    info = choix_de(m.pack, m.type_id, r["iid"])
    if info is None:
        raise ValueError("cet élément n'a pas de liste de choix")
    if info.get("collection"):
        raise ValueError("cette liste vient d'une collection : modifiez la collection")
    return info


def _choix(m, r):
    info = _choix_modifiable(m, r)
    for o in m.g[info["cible"]]["entrees"]["options"]:
        if o.get("valeur") in r["choix"]:
            nouveau = r["choix"][o["valeur"]]
            if (nouveau.get("libelle") or "").strip():
                o["libelle"] = nouveau["libelle"].strip()
            if info["genre"] == "texte" and nouveau.get("texte") is not None and not o.get("libre"):
                o["texte"] = nouveau["texte"]


def _choix_liste(m, r):
    _choix_modifiable(m, r)
    _regler_liste(m.pack, m.type_id, m.g, r["iid"], m.dossier, r["choix_liste"])


def _choix_libre(m, r, cle: str, genre: str, defaut: str):
    """Un choix « libre » (le champ de saisie de l'élément sert alors : texte à écrire, ou image à choisir) : un nom l'ajoute ou le renomme, une chaîne vide le retire."""
    info = _choix_modifiable(m, r)
    if info["genre"] != genre:
        raise ValueError("seule une liste de textes peut proposer un texte libre" if genre == "texte" else "seule une liste d'images peut proposer une image personnalisée")
    ent = m.g[info["cible"]]["entrees"]
    sans = [o for o in ent["options"] if not (isinstance(o, dict) and o.get("libre"))]
    nom = r[cle].strip()
    if nom:
        pris = {o.get("valeur") for o in sans if isinstance(o, dict)}
        valeur = defaut
        while valeur in pris:
            valeur += "_"
        sans.append({"valeur": valeur, "libelle": nom, "libre": True})
    ent["options"] = sans


def _texte_libre(m, r):
    _choix_libre(m, r, "texte_libre", "texte", "libre")


def _image_libre(m, r):
    """Un choix « image personnalisée » : l'utilisateur choisit lui-même l'image de la carte (bibliothèque d'images)."""
    _choix_libre(m, r, "image_libre", "image", "perso")


def _autre_collection(m, r):
    """Le choix « Autre… » de CET élément : un nom l'ajoute ou le renomme, une chaîne vide le retire ; le nom de la collection remet le réglage par défaut (la collection n'est pas modifiée)."""
    info = choix_de(m.pack, m.type_id, r["iid"])
    if not info or not info.get("collection"):
        raise ValueError("cet élément ne lit pas de collection")
    nom = r["autre_collection"].strip()
    col = info["collection"]
    entrees = m.g[info["cible"]]["entrees"]
    entrees["options"] = ecrire_jeton(col["id"], None if nom == col["autre"] else nom)


def _gestion_collection(m, r):
    """Autorise (ou non) l'utilisateur à ouvrir la collection de la liste depuis la carte ; écrit sur l'élément et sur son élément de service."""
    info = choix_de(m.pack, m.type_id, r["iid"])
    if not info or not info.get("collection"):
        raise ValueError("cet élément ne lit pas de collection")
    for i in {r["iid"], info["cible"]}:
        ui = m.g[i].setdefault("ui", {})
        if r["gestion_collection"]:
            ui.pop("gestion_collection", None)
        else:
            ui["gestion_collection"] = False
        if not ui:
            m.g[i].pop("ui")


def _ordre_champs(m, r):
    iid = r["iid"]
    valides = {l["cle"] for l in libelles_element(m.pack, m.type_id, iid) if l["onglet"] == "contenu"}
    liste = [c for c in r["ordre_champs"] if c in valides]
    if liste:
        m.g[iid].setdefault("ui", {})["ordre_champs"] = liste
    else:
        m.g[iid].get("ui", {}).pop("ordre_champs", None)


def _etat(m, r):
    iid = r["iid"]
    if r["etat"] not in ("oui", "option", "non"):
        raise ValueError("état inconnu")
    m.g[iid]["etat"] = r["etat"]

    def oublier(st):                  # un état propre à une variante ne doit pas contredire le nouveau réglage
        if isinstance(st.get("etats"), dict) and iid in st["etats"]:
            del st["etats"][iid]
            return True
        return False
    m.sur_styles(oublier)


def _libelles(m, r):
    iid = r["iid"]
    champs = m.g[iid].setdefault("ui", {}).setdefault("champs", {})
    valides = {l["cle"] for l in libelles_element(m.pack, m.type_id, iid)}
    for cle, texte in r["libelles"].items():
        if cle not in valides:
            raise ValueError(f"champ inconnu : {cle}")
        texte = (texte or "").strip()
        if texte:
            champs.setdefault(cle, {})["libelle"] = texte
        else:                                              # vide : le texte par défaut revient
            champs.get(cle, {}).pop("libelle", None)
            if not champs.get(cle, True):
                champs.pop(cle, None)


def _emplacement(m, r):
    inst, actif = m.g[r["iid"]], r["emplacement_actif"]
    if actif not in ("contenu", "style"):
        raise ValueError("emplacement inconnu")
    if actif == "contenu":
        inst["emplacement"] = {**(inst.get("emplacement") or {}), "actif": "contenu"}
        return
    e = {k: v for k, v in (inst.get("emplacement") or {}).items() if k != "actif"}
    if e:
        inst["emplacement"] = e
    else:
        inst.pop("emplacement", None)


def _verrou(m, r):
    iid, valeur = r["iid"], bool(r["verrou"])

    def poser(st):
        if not st.get("variante"):
            return False
        v = st["verrous"] if isinstance(st.get("verrous"), dict) else {}
        v[iid] = valeur
        st["verrous"] = v
        return True
    m.sur_styles(poser)


# réglage -> (clés qui le déclenchent, traitement) ; l'ordre est celui de l'application
_REGLAGES = [
    (("nom",), _nom), (("fixe",), _fixe), (("selecteur",), _selecteur), (("table", "colonne", "saisie"), _table),
    (("choix",), _choix), (("choix_liste",), _choix_liste), (("texte_libre",), _texte_libre), (("image_libre",), _image_libre), (("gestion_collection",), _gestion_collection), (("autre_collection",), _autre_collection), (("ordre_champs",), _ordre_champs), (("etat",), _etat),
    (("libelles",), _libelles), (("blocs",), regler_blocs), (("emplacement_actif",), _emplacement), (("verrou",), _verrou),
]
_CLES = {c for cles, _ in _REGLAGES for c in cles}


def regler_element(pack, type_id: str, iid: str, **reglages) -> None:
    """Change les réglages d'un élément du type personnel. Réglages possibles : `nom`, `fixe` (ce qui est définitif, pour TOUTES les variantes), `verrou`
    (verrou de calque par défaut, écrit dans chaque variante), `etat`, `emplacement_actif`, `libelles`, `ordre_champs`, `choix`, `choix_liste`, `image_libre`, `texte_libre` (nom du choix « texte libre », vide pour le retirer), `autre_collection` (choix « Autre… » d'une liste de collection : un nom, vide pour le retirer), `gestion_collection` (faux : pas de bouton « … » vers la collection sur la carte), `selecteur`, `blocs` (conteneur de blocs : `modeles` et `reglages`, voir `types_perso.blocs`),
    `table` / `colonne` / `saisie`. Un réglage à None est ignoré. Une version de sécurité est faite d'abord ; une erreur n'écrit rien."""
    inconnus = set(reglages) - _CLES
    if inconnus:
        raise TypeError(f"réglage inconnu : {', '.join(sorted(inconnus))}")
    r = {k: v for k, v in reglages.items() if v is not None and (v or k not in ("choix", "libelles"))}      # un dictionnaire vide ne règle rien
    r["iid"] = iid
    with modifier_type(pack, type_id, f"avant réglage {iid}") as m:
        if iid not in m.g:
            raise ValueError(f"élément inconnu : {iid}")
        if "nom" in r and not r["nom"].strip():
            raise ValueError("le nom est obligatoire")
        for cles, traiter in _REGLAGES:
            if any(c in r for c in cles):
                traiter(m, r)


def _valeur_libre(lib: str, n: int, prises: set) -> str:
    """`lib`, ou `lib_<k>` (k à partir de n) : la première valeur non prise (le compteur avance, donc la boucle se termine toujours)."""
    valeur, k = lib, n
    while valeur in prises:
        valeur = f"{lib}_{k}"
        k += 1
    return valeur


def _regler_liste(pack, type_id: str, g: dict, iid: str, dossier: Path, liste: list) -> None:
    """Remplace la liste des choix d'un élément (ordre, ajouts, retraits). Chaque entrée : {valeur?, libelle, texte?, fichier?} ; une `valeur` connue garde son choix
    (donc les cartes qui l'utilisent), sans `valeur` c'est un nouveau choix (pour une image : `fichier` obligatoire). Les choix « libres » restent en fin de liste."""
    from .. import recettes as rc
    info = _choix_de(pack, type_id, iid)
    if info is None:
        raise ValueError("cet élément n'a pas de liste de choix")
    ent = g[info["cible"]]["entrees"]
    anciens = [o for o in ent["options"] if isinstance(o, dict)]
    libres = [o for o in anciens if o.get("libre")]
    par_valeur = {o.get("valeur"): o for o in anciens if not o.get("libre")}
    if not liste:
        raise ValueError("une liste garde au moins un choix")
    neuves, pris = [], set()
    for n, e in enumerate(liste, 1):
        lib = (e.get("libelle") or "").strip()
        if not lib:
            raise ValueError("chaque choix a un nom")
        o = dict(par_valeur[e["valeur"]]) if e.get("valeur") in par_valeur else None
        if o is None:
            valeur = _valeur_libre(lib, n, pris | set(par_valeur))
            o = {"valeur": valeur}
            if info["genre"] == "image":
                if not e.get("fichier"):
                    raise ValueError(f"choisissez une image pour « {lib} »")
                o["image"] = rc._copier_image(e["fichier"], dossier, _nom_image_libre(dossier, f"{iid}_choix"))
                o["pos"] = [0, 0]
        o["libelle"] = lib
        if info["genre"] == "texte":
            o["texte"] = e["texte"] if e.get("texte") is not None else o.get("texte", lib)
        if o["valeur"] in pris:
            raise ValueError(f"deux choix portent la même valeur : {o['valeur']}")
        pris.add(o["valeur"])
        neuves.append(o)
    ent["options"] = neuves + libres
