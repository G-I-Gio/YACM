"""Lit une ligne d'une table d'après une clé (la valeur d'un autre élément).

table = {"colonnes": [noms], "lignes": [{"cle": …, "valeurs": [une par colonne]}]}. La clé est comparée comme texte nettoyé (espaces de tête et de fin ôtés),
exactement : « 4 » ne correspond ni à « 4+ » ni à « 04 ». Sorties : `texte` (la valeur de la colonne `colonne`, vide si aucune), `valeurs` (toute la ligne, dans l'ordre
des colonnes), `trouve`. Clé sans ligne : rien n'est affiché (sorties vides) et le rapport de rendu porte un avertissement ; une clé vide ne prévient pas."""
from yacm_engine.api import tr


def propre(x) -> str:
    return "" if x is None else str(x).strip()


def rendu(c):
    t = c.v("table") or {}
    cle = propre(c.v("cle"))
    ligne = next((l for l in (t.get("lignes") or []) if isinstance(l, dict) and propre(l.get("cle")) == cle), None)
    if ligne is None:
        if cle:
            c.rep.warnings.append(tr("« {nom} » : la table n'a pas de ligne pour « {cle} »", nom=tr(c.nom), cle=cle))
        return {"texte": "", "valeurs": [], "trouve": False}
    vals = ["" if v is None else str(v) for v in (ligne.get("valeurs") or [])]
    col = propre(c.v("colonne"))
    cols = [propre(x) for x in (t.get("colonnes") or [])]
    texte = vals[cols.index(col)] if col in cols and cols.index(col) < len(vals) else ""
    return {"texte": texte, "valeurs": vals, "trouve": True}
