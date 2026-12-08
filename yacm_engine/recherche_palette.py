"""Recherche, classement et noms des entrées d'une palette (dégradés, couleurs nommées) : sans Qt, sans accès aux fichiers.

Une entrée peut porter un `groupe` (une seule rubrique, pour le rangement) et des `tags` (plusieurs mots libres, pour la recherche). Tout ce qui vient d'un fichier
(pack, utilisateur, deck reçu) est lu avec la même tolérance : une valeur du mauvais type ou démesurée est ignorée, jamais une exception.
Les comparaisons de texte ne tiennent compte ni des accents ni des majuscules."""
from __future__ import annotations

import unicodedata

from .entrees_palette import cle_tri

MAX_ETIQUETTES = 20                     # étiquettes par entrée (celles de l'auteur et les miennes séparément)
MAX_LONGUEUR = 40                       # caractères d'une étiquette
MAX_GROUPE = 60                         # caractères d'un nom de groupe


def normaliser(texte) -> str:
    """Texte comparable : sans accents, en minuscules, espaces simples ; « » si ce n'est pas du texte."""
    if not isinstance(texte, str):
        return ""
    sans = "".join(c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c))
    return " ".join(sans.casefold().split())


def etiquettes_valides(brut) -> list[str]:
    """Liste d'étiquettes propre : textes non vides, espaces nettoyés, tronqués à `MAX_LONGUEUR`, sans doublon (accents et casse ignorés), `MAX_ETIQUETTES` au plus.
    Une chaîne seule compte pour une étiquette ; tout autre type donne une liste vide."""
    if isinstance(brut, str):
        brut = [brut]
    if not isinstance(brut, (list, tuple)):
        return []
    vues, out = set(), []
    for t in brut:
        if not isinstance(t, str):
            continue
        t = " ".join(t.split())[:MAX_LONGUEUR].strip()
        cle = normaliser(t)
        if cle and cle not in vues:
            vues.add(cle)
            out.append(t)
        if len(out) >= MAX_ETIQUETTES:
            break
    return out


def groupe_valide(brut) -> str:
    """Nom de groupe propre (espaces nettoyés, `MAX_GROUPE` caractères), « » s'il n'y en a pas ou si ce n'est pas du texte."""
    return " ".join(brut.split())[:MAX_GROUPE] if isinstance(brut, str) else ""


def nettoyer_entree(e: dict, signaler=None) -> None:
    """Remet `groupe` et `tags` d'une entrée en forme (ou les retire). `signaler(clé)` est appelé quand une valeur a dû être corrigée ou ignorée (contrôleur de pack)."""
    for cle, valide, conforme in (("groupe", groupe_valide, lambda b, p: isinstance(b, str) and b.strip() == b and len(b) <= MAX_GROUPE),
                                  ("tags", etiquettes_valides, lambda b, p: isinstance(b, list) and len(p) == len(b))):
        if cle not in e:
            continue
        brut, propre = e[cle], valide(e[cle])
        if signaler and brut not in (None, "", []) and not conforme(brut, propre):
            signaler(cle)
        if propre:
            e[cle] = propre
        else:
            del e[cle]


def etiquettes_de(entree: dict, perso=None) -> list[str]:
    """Étiquettes d'une entrée : celles de l'auteur, puis les miennes (`perso`) qui n'y sont pas déjà."""
    return etiquettes_valides([*etiquettes_valides(entree.get("tags")), *etiquettes_valides(perso)])


def _texte_recherche(entree: dict, perso) -> str:
    return normaliser(" ".join([str(entree.get("nom", "")), groupe_valide(entree.get("groupe")), *etiquettes_de(entree, perso)]))


def chercher(entrees: dict, requete: str = "", perso: dict | None = None, favoris=()) -> list[str]:
    """Identifiants des entrées qui répondent à la `requete` (chaque mot doit se retrouver dans le nom, le groupe ou une étiquette), les favoris d'abord,
    puis l'ordre d'affichage habituel (`ordre`, groupe, nom). Requête vide : toutes. `perso` : {identifiant: étiquettes personnelles}."""
    mots = normaliser(requete).split()
    perso = perso if isinstance(perso, dict) else {}
    fav = {f for f in favoris if isinstance(f, str)}
    trouves = [i for i, e in entrees.items() if isinstance(e, dict) and all(m in _texte_recherche(e, perso.get(i)) for m in mots)]
    trouves.sort(key=lambda i: (i not in fav, *cle_tri(entrees[i])))
    return trouves


def regrouper(ids: list[str], entrees: dict, groupe_par_defaut: str = "") -> list[tuple[str, list[str]]]:
    """[(groupe, [identifiants])] dans l'ordre où chaque groupe apparaît pour la première fois ; les entrées sans groupe vont dans `groupe_par_defaut`."""
    out: dict[str, list[str]] = {}
    for i in ids:
        e = entrees.get(i)
        out.setdefault(groupe_valide(e.get("groupe") if isinstance(e, dict) else None) or groupe_par_defaut, []).append(i)
    return list(out.items())


def etiquettes_connues(entrees: dict, perso: dict | None = None) -> list[tuple[str, int]]:
    """[(étiquette, nombre d'entrées)] pour la complétion et le filtre : une seule graphie par étiquette (la première rencontrée), les plus employées d'abord."""
    perso = perso if isinstance(perso, dict) else {}
    graphie: dict[str, str] = {}
    nombre: dict[str, int] = {}
    for i, e in entrees.items():
        if not isinstance(e, dict):
            continue
        for t in etiquettes_de(e, perso.get(i)):
            cle = normaliser(t)
            graphie.setdefault(cle, t)
            nombre[cle] = nombre.get(cle, 0) + 1
    return sorted(((graphie[c], n) for c, n in nombre.items()), key=lambda x: (-x[1], normaliser(x[0])))


def nom_pris(entrees: dict, nom: str, sauf: str | None = None) -> tuple[str | None, str | None]:
    """(identifiant d'une des miennes, identifiant d'une entrée verrouillée) qui portent déjà ce nom (accents, casse et espaces ignorés) ; `sauf` : l'entrée qu'on modifie.
    L'un ou l'autre vaut None s'il n'y en a pas. Une entrée « verrouillée » est celle du pack ou du fichier : on ne la remplace jamais."""
    cle = normaliser(nom)
    mien = verrou = None
    if not cle:
        return None, None
    for i, e in entrees.items():
        if i == sauf or not isinstance(e, dict) or normaliser(e.get("nom", i)) != cle:
            continue
        if e.get("_origine") == "USERDATA":
            mien = mien or i
        else:
            verrou = verrou or i
    return mien, verrou


class NomPrisError(ValueError):
    """Le nom demandé est déjà celui d'une autre entrée. `existant` : son identifiant ; `verrouille` : elle est du pack ou du fichier (pas de remplacement possible)."""

    def __init__(self, nom: str, existant: str, verrouille: bool):
        super().__init__(nom)
        self.nom, self.existant, self.verrouille = nom, existant, verrouille


def nom_libre(entrees: dict, base: str, modele: str, modele_n: str) -> str:
    """Premier nom libre à partir de `base` : `base` lui-même, puis `modele` avec `{n}` remplacé par `base`, puis `modele_n` avec `{n}` et `{k}` (2, 3…)
    (ex. « {n} (copie) », « {n} (copie {k}) ») ; le remplacement est littéral : un nom qui contient des accolades ne gêne pas."""
    candidat, k = base, 1
    while any(normaliser(e.get("nom", i)) == normaliser(candidat) for i, e in entrees.items() if isinstance(e, dict)):
        k += 1
        candidat = (modele if k == 2 else modele_n).replace("{k}", str(k - 1)).replace("{n}", base)
    return candidat
