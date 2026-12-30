"""Garde de structure d'une carte lue (fichier modifié à la main, import, version ancienne) : chaque champ de premier niveau a le type attendu, sinon il est écarté
(`valeurs`, `etats`, `verrous`, `style_origine` : dictionnaires ; `langue`, `type`, `variante`, `pack` : texte ; `objets` : liste d'objets libres, c'est-à-dire de
dictionnaires qui ont un `id`, les autres sont ignorés). Avec le pack, les `valeurs` dont le type n'est pas celui de l'entrée du nœud (« texte » dans un nombre…) sont aussi
écartées ou converties, pour que les champs retrouvent leur défaut. Renvoie la carte elle-même quand elle est saine."""
from .valeurs_typees import corrige
_DICTS = ("valeurs", "etats", "verrous", "style_origine")
_TEXTES = ("langue", "type", "variante", "pack")


def _objets_sains(objets) -> list | None:
    """La liste d'objets nettoyée, ou `None` quand `objets` est déjà sain (ou absent)."""
    if not isinstance(objets, list):                  # absent… ou `null` (alors : aucun objet)
        return []
    sains = [o for o in objets if isinstance(o, dict) and "id" in o]
    return None if len(sains) == len(objets) else sains


def _valeurs_saines(valeurs: dict, t: dict, pack) -> dict | None:
    """Les `valeurs` nettoyées selon le type des entrées du nœud (adresse « instance.entrée ») : une valeur mal typée est retirée (le défaut s'applique), une valeur
    convertible est convertie. `None` si tout est conforme."""
    graphe, sortie = t.get("graphe") or {}, dict(valeurs)
    for adresse, v in valeurs.items():
        iid, _, entree = str(adresse).partition(".")
        inst = graphe.get(iid)
        node = pack.node_of(inst) if isinstance(inst, dict) else None
        spec = node.entrees.get(entree) if node is not None else None
        if spec is None:
            continue
        nv, ok = corrige(spec.get("type"), v)
        if not ok:
            del sortie[adresse]
        elif nv is not v:
            sortie[adresse] = nv
    return None if len(sortie) == len(valeurs) and all(sortie[k] is valeurs[k] for k in sortie) else sortie


def _ecarts(card: dict) -> set:
    """Champs de premier niveau d'un type inattendu (`style_origine` aussi quand son `id` n'est pas un texte : il sert de clé de recherche des styles)."""
    ecart = {k for k in _DICTS if k in card and not isinstance(card[k], dict)}
    ecart |= {k for k in _TEXTES if card.get(k) is not None and not isinstance(card[k], str)}
    origine = card.get("style_origine")
    if isinstance(origine, dict) and not isinstance(origine.get("id", ""), str):
        ecart.add("style_origine")
    return ecart


def assainir(card, pack=None) -> dict:
    if not isinstance(card, dict):
        return {}
    ecart = _ecarts(card)
    objets = _objets_sains(card.get("objets")) if "objets" in card else None
    valeurs = _valeurs_dans_type(card, ecart, pack)
    if not ecart and objets is None and valeurs is None:
        return card
    sain = {k: v for k, v in card.items() if k not in ecart}
    if objets is not None:
        sain["objets"] = objets
    if valeurs is not None:
        sain["valeurs"] = valeurs
    return sain


def _valeurs_dans_type(card: dict, ecart: set, pack) -> dict | None:
    t = pack.types.get(card.get("type")) if pack is not None and isinstance(card.get("type"), str) else None
    if t is None or "valeurs" in ecart or not isinstance(card.get("valeurs"), dict):
        return None
    return _valeurs_saines(card["valeurs"], t, pack)
