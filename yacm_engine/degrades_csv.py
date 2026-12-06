"""Import / export de dégradés au format CSV : `NOM_DU_DEGRADE;VALEUR1;POSITION_DU_SLIDER_VALEUR_1;VALEUR2;POSITION_DU_SLIDER_VALEUR_2`.
Une ligne par dégradé ; couleurs en `#rrggbb`, positions de 0.0 (haut) à 1.0 (bas). Au-delà de deux repères, les colonnes continuent par paires
(`VALEUR3;POSITION_DU_SLIDER_VALEUR_3`…). Les lignes invalides sont signalées une à une, jamais ignorées en silence."""
from __future__ import annotations

import csv
import io
import re

from .i18n import tr

MAX_LIGNES = 5000            # un tableur de dégradés n'en a pas plus ; au-delà, c'est autre chose qu'une liste de dégradés
MAX_OCTETS = 2_000_000
ENTETE = ("NOM_DU_DEGRADE", "VALEUR1", "POSITION_DU_SLIDER_VALEUR_1", "VALEUR2", "POSITION_DU_SLIDER_VALEUR_2")
_COULEUR = re.compile(r"^#?([0-9a-fA-F]{6})$")


def entete(n: int) -> list[str]:
    """Ligne d'en-tête pour des dégradés qui ont jusqu'à `n` repères (au moins deux)."""
    return list(ENTETE) + [c for i in range(3, max(n, 2) + 1) for c in (f"VALEUR{i}", f"POSITION_DU_SLIDER_VALEUR_{i}")]


def _position(pos) -> str:
    """Position écrite comme dans l'exemple : au moins une décimale (0.0, 1.0, 0.35)."""
    t = f"{float(pos):.4f}".rstrip("0")
    return t + "0" if t.endswith(".") else t


def ecrire(degrades: list[dict]) -> str:
    """Texte CSV (séparateur « ; », positions avec un point) de `[{"nom", "stops": [{"pos", "couleur"}]}]`."""
    sortie = io.StringIO()
    w = csv.writer(sortie, delimiter=";", lineterminator="\r\n")
    w.writerow(entete(max((len(d["stops"]) for d in degrades), default=2)))
    for d in degrades:
        ligne = [d["nom"]]
        for s in sorted(d["stops"], key=lambda s: s["pos"]):
            ligne += [str(s["couleur"]).upper(), _position(s["pos"])]
        w.writerow(ligne)
    return sortie.getvalue()


def _repere(couleur: str, position: str) -> dict:
    m = _COULEUR.match(couleur.strip())
    if not m:
        raise ValueError(tr("couleur invalide « {c} »", c=couleur.strip()))
    try:
        pos = float(position.strip().replace(",", "."))
    except ValueError:
        raise ValueError(tr("position invalide « {p} »", p=position.strip())) from None
    if not 0.0 <= pos <= 1.0:
        raise ValueError(tr("position hors de 0 à 1 : {p}", p=position.strip()))
    return {"pos": pos, "couleur": "#" + m.group(1).lower()}


def _ligne(cases: list[str]) -> dict:
    nom, reste = cases[0].strip(), [c for c in cases[1:]]
    while reste and not reste[-1].strip():
        reste.pop()                                           # cases vides en fin de ligne (tableur)
    nom = "".join(c for c in nom if c.isprintable())[:120]       # pas de caractères de contrôle ni de nom démesuré
    if not nom:
        raise ValueError(tr("nom manquant"))
    if len(reste) < 4 or len(reste) % 2:
        raise ValueError(tr("il faut au moins deux couleurs, chacune suivie de sa position"))
    stops = sorted((_repere(reste[i], reste[i + 1]) for i in range(0, len(reste), 2)), key=lambda s: s["pos"])
    return {"nom": nom, "stops": stops}


def lire(texte: str) -> tuple[list[dict], list[str]]:
    """(dégradés lus, messages d'erreur « ligne N : … »). L'en-tête est facultatif ; « ; » est le séparateur (à défaut « , »).
    Un fichier trop gros, ou aux cases démesurées ou illisibles (octet nul), est refusé avec un message : ValueError."""
    if len(texte) > MAX_OCTETS:
        raise ValueError(tr("fichier trop gros pour une liste de dégradés"))
    texte = texte.lstrip("\ufeff")
    premiere = texte.splitlines()[0] if texte.strip() else ""
    delim = ";" if ";" in premiere or "," not in premiere else ","
    lus, erreurs = [], []
    try:
        for n, cases in enumerate(csv.reader(io.StringIO(texte), delimiter=delim), start=1):
            if n > MAX_LIGNES:
                raise ValueError(tr("plus de {k} lignes : fichier refusé", k=MAX_LIGNES))
            if not any(c.strip() for c in cases) or (n == 1 and cases[0].strip().upper() == ENTETE[0]):
                continue
            try:
                lus.append(_ligne(cases))
            except ValueError as exc:
                erreurs.append(tr("ligne {n} : {e}", n=n, e=exc))
    except csv.Error as exc:                                   # octet nul, case de plus de 128 Ko…
        raise ValueError(tr("fichier illisible : {e}", e=exc)) from None
    return lus, erreurs
