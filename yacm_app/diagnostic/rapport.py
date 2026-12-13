"""Rapport de diagnostic : construit les données (schéma complet), les rend en JSON neutre (clés techniques) et en texte lisible dans la langue de l'interface,
après avoir masqué ce qui identifie la personne (nom d'utilisateur, dossier personnel, nom de la machine)."""
from __future__ import annotations

import getpass
import json
import platform
import re
import sys
import time
from pathlib import Path

from yacm_engine import i18n
from yacm_engine.i18n import tr, tr_marque

from . import collecte, schema

FORMAT = 1


# ----------------------------------------------------------------------------------------------------------------------- données
def construire(app, fenetre=None, ws=None, sections: list[str] | None = None, commandes: list[dict] | None = None, mesures: dict | None = None) -> dict:
    """Rapport complet (toutes les clés, `None` si indisponible). `sections` limite aux sections demandées (les autres restent vides et ne sont pas écrites).
    `commandes` et `mesures` : voir `collecte.collecter`."""
    donnees = schema.remplir(schema.vide(), collecte.collecter(app, fenetre, ws, commandes, mesures))
    if sections is not None:
        donnees = {s: v for s, v in donnees.items() if s in sections}
    return donnees


# ----------------------------------------------------------------------------------------------------------------------- masquage
def _masques(domicile=None, utilisateur=None, machine=None) -> list[tuple[re.Pattern, str]]:
    domicile = str(domicile if domicile is not None else Path.home())
    placeholder = "%USERPROFILE%" if sys.platform == "win32" else "~"
    regles = []
    for variante in {domicile, domicile.replace("\\", "/"), domicile.replace("/", "\\")}:
        if len(variante) > 3:
            regles.append((re.compile(re.escape(variante), re.I), placeholder))
    try:
        utilisateur = utilisateur if utilisateur is not None else getpass.getuser()
    except (OSError, KeyError, ImportError):
        utilisateur = ""
    if utilisateur and len(utilisateur) >= 3:
        regles.append((re.compile(re.escape(utilisateur), re.I), "<utilisateur>"))
    machine = machine if machine is not None else platform.node()
    if machine and len(machine) >= 3:
        regles.append((re.compile(re.escape(machine), re.I), "<machine>"))
    return regles


def masquer(valeur, domicile=None, utilisateur=None, machine=None):
    """Remplace le dossier personnel, le nom d'utilisateur et le nom de la machine, dans un texte ou récursivement dans listes et dictionnaires."""
    regles = _masques(domicile, utilisateur, machine)

    def aller(v):
        if isinstance(v, str):
            for motif, rempl in regles:
                v = motif.sub(rempl, v)
            return v
        if isinstance(v, list):
            return [aller(x) for x in v]
        if isinstance(v, dict):
            return {aller(k) if isinstance(k, str) else k: aller(x) for k, x in v.items()}
        return v
    return aller(valeur)


# ----------------------------------------------------------------------------------------------------------------------- JSON
def en_json(donnees: dict, date: str | None = None) -> str:
    """Instantané aux clés techniques stables, comparable d'une machine ou d'une langue à l'autre (valeurs masquées)."""
    corps = {"format": FORMAT, "date": date or time.strftime("%Y-%m-%d %H:%M:%S"), "langue": i18n.current(), "sans_objet": sorted(schema.sans_objet(sys.platform, donnees)),
             "donnees": masquer(donnees)}
    return json.dumps(corps, ensure_ascii=False, indent=2) + "\n"


# ----------------------------------------------------------------------------------------------------------------------- texte
def _carte(c: dict) -> str:
    morceaux = [c.get("nom") or tr("indisponible")]
    if c.get("fournisseur"):
        morceaux.append(str(c["fournisseur"]))
    pilote = c.get("pilote_version") or c.get("pilote")
    if pilote:
        morceaux.append(tr("pilote {v}", v=pilote) + (f" ({c['pilote_date']})" if c.get("pilote_date") else ""))
    if c.get("memoire_mo"):
        morceaux.append(tr("{n} Mo", n=c["memoire_mo"]))
    return " · ".join(morceaux)


def _ecran(e: dict) -> str:
    return tr("{nom} : {l}x{h} · échelle {e} · {hz} Hz · {ppp} ppp · {p} bits", nom=e.get("nom"), l=e.get("largeur"), h=e.get("hauteur"), e=e.get("echelle"),
              hz=e.get("hz"), ppp=e.get("ppp"), p=e.get("profondeur"))


def _bridage(v: dict) -> str:
    etat = tr_marque(schema.VALEURS["alimentation.bridage"].get(v.get("valeur"), "inconnu"))
    raisons = [tr_marque(schema.RAISONS.get(r, r)) for r in v.get("raisons") or []]
    return etat + (" : " + ", ".join(raisons) if raisons else "")


def _commande(c: dict) -> str:
    return " · ".join((c.get("ligne", ""), tr_marque(schema.ETATS_COMMANDE.get(c.get("etat"), "échec ou délai dépassé")), tr("{n} ms", n=c.get("duree_ms", 0))))


_FORMATS = {
    "consentement.commandes": lambda v: [_commande(c) for c in v] or [tr("aucune")],
    "alimentation.bridage": lambda v: [_bridage(v)],
    "gpu.cartes": lambda v: [_carte(c) for c in v] or [tr("aucune")],
    "ecrans.liste": lambda v: [_ecran(e) for e in v] or [tr("aucun")],
}


def _generique(valeur) -> list[str]:
    if isinstance(valeur, dict):
        return [f"{k}={v}" for k, v in valeur.items()] or [tr("aucune")]
    if isinstance(valeur, list):
        return [str(x) for x in valeur] or [tr("aucun")]
    return [str(valeur)]


def formater(cle: str, valeur, sans_objet: frozenset | set = frozenset(), non_demande: frozenset | set = frozenset()) -> list[str]:
    """Lignes de texte d'une valeur : la première suit le libellé, les suivantes sont des éléments de liste. `sans_objet` : clés qui n'existent pas sur ce système."""
    if valeur is None:
        return [tr("sans objet") if cle in sans_objet else tr("non demandé") if cle in non_demande else tr("non mesuré") if cle.startswith("performances.") else tr("indisponible")]
    if isinstance(valeur, bool):
        return [tr("oui") if valeur else tr("non")]
    if cle in _FORMATS:
        return _FORMATS[cle](valeur)
    if isinstance(valeur, str) and cle in schema.VALEURS:
        return [tr_marque(schema.VALEURS[cle].get(valeur, valeur))]
    return _generique(valeur)


def _lignes_section(section: str, valeurs: dict, sans_objet=frozenset(), non_demande=frozenset()) -> list[str]:
    sortie = [f"[{tr_marque(dict(schema.SECTIONS)[section])}]"]
    for champ, libelle in schema.CHAMPS[section]:
        cle = f"{section}.{champ}"
        lignes = formater(cle, valeurs.get(champ), sans_objet, non_demande)
        v = valeurs.get(champ)
        if isinstance(v, (list, dict)) and v and cle != "alimentation.bridage":              # liste ou dictionnaire non vide : une ligne par élément
            sortie.append(f"  {tr_marque(libelle)} ({cle}) :")
            sortie += [f"    - {x}" for x in lignes]
        else:
            sortie.append(f"  {tr_marque(libelle)} ({cle}) : {lignes[0]}")
    return sortie


def en_texte(donnees: dict, date: str | None = None, notes: list[str] | None = None) -> str:
    """Texte lisible, dans la langue de l'interface, valeurs masquées. Chaque ligne garde sa clé technique entre parenthèses.
    `notes` : lignes ajoutées sous l'en-tête (déjà traduites)."""
    donnees = masquer(donnees)
    tete = [f"===== {tr('Diagnostic YACM')} — {date or time.strftime('%Y-%m-%d %H:%M:%S')} =====",
            tr("Ce rapport ne contient que des lectures du système : rien n'est modifié."),
            tr("Votre nom d'utilisateur, votre dossier personnel et le nom de la machine sont masqués."),
            tr("Le fichier reste sur votre ordinateur tant que vous ne le partagez pas.")] + list(notes or [])
    corps = []
    for section, _ in schema.SECTIONS:
        if section in donnees:
            corps += _lignes_section(section, donnees[section], schema.sans_objet(sys.platform, donnees), schema.non_demandees(donnees))
    return "\n".join(tete + corps) + "\n"
