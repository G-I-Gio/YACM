"""Schéma du rapport de diagnostic : mêmes sections et mêmes clés sur tous les systèmes (valeur `None` = « indisponible », jamais de clé absente).

Les clés (« section.cle ») sont techniques et stables ; les libellés sont à traduire au moment d'écrire le texte (`N_` : texte marqué, traduit plus tard).
Les valeurs de vocabulaire fermé (source d'alimentation, mode…) sont stockées sous forme de codes neutres ; `VALEURS` donne leur libellé."""
from __future__ import annotations

from yacm_engine.i18n import N_

SECTIONS = [
    ("systeme", N_("Système")),
    ("cpu", N_("Processeur")),
    ("memoire", N_("Mémoire")),
    ("gpu", N_("Carte graphique")),
    ("alimentation", N_("Alimentation")),
    ("ecrans", N_("Écrans")),
    ("fenetre", N_("Fenêtre")),
    ("processus", N_("Processus YACM")),
    ("qt", N_("Qt")),
    ("python", N_("Python")),
    ("appli", N_("Application")),
    ("performances", N_("Performances (mesure à la demande)")),
    ("consentement", N_("Commandes externes")),
]

CHAMPS = {
    "systeme": [("os", N_("Système d'exploitation")), ("build", N_("Numéro de version")), ("architecture", N_("Architecture")),
                ("langue", N_("Langue du système")), ("session", N_("Type de session")), ("collecte_detaillee", N_("Collecte détaillée prise en charge"))],
    "cpu": [("nom", N_("Modèle")), ("threads", N_("Threads (processeurs logiques)")), ("coeurs", N_("Cœurs physiques")),
            ("frequence_base_mhz", N_("Fréquence de base (MHz)")), ("frequence_mhz", N_("Fréquence actuelle (MHz)")), ("frequence_max_mhz", N_("Fréquence maximale (MHz)")), ("gouverneur", N_("Gouverneur de fréquence"))],
    "memoire": [("totale_mo", N_("Mémoire totale (Mo)")), ("disponible_mo", N_("Mémoire disponible (Mo)"))],
    "gpu": [("cartes", N_("Cartes graphiques")), ("preference_appli", N_("Préférence de Windows pour YACM"))],
    "alimentation": [("source", N_("Source")), ("charge_pct", N_("Charge de la batterie (%)")), ("batterie_presente", N_("Batterie présente")),
                     ("economiseur", N_("Économiseur de batterie")), ("plan", N_("Plan d'alimentation")), ("plan_nom", N_("Nom du plan d'alimentation")), ("mode", N_("Mode d'alimentation")),
                     ("bridage", N_("Bridage possible"))],
    "ecrans": [("liste", N_("Écrans"))],
    "fenetre": [("taille", N_("Taille")), ("position", N_("Position")), ("ecran", N_("Écran")), ("echelle", N_("Échelle d'affichage")), ("etat", N_("État"))],
    "processus": [("pid", N_("Identifiant du processus")), ("memoire_mo", N_("Mémoire utilisée (Mo)")), ("memoire_pic_mo", N_("Pic de mémoire (Mo)")),
                  ("temps_cpu_s", N_("Temps CPU (s)")), ("threads", N_("Threads du système")), ("threads_python", N_("Threads Python")),
                  ("mode_efficacite", N_("Mode efficacité de Windows")), ("modules_total", N_("Modules chargés")),
                  ("modules_etrangers", N_("Modules hors Windows, Python et YACM"))],
    "qt": [("version", N_("Version de Qt")), ("pyside", N_("Version de PySide")), ("plateforme", N_("Plateforme Qt")), ("style", N_("Style")),
           ("variables", N_("Variables d'environnement Qt"))],
    "python": [("version", N_("Version")), ("implementation", N_("Implémentation")), ("architecture", N_("Architecture"))],
    "appli": [("version", N_("Version de YACM")), ("pack", N_("Pack ouvert")), ("niveau_debug", N_("Niveau de debug"))],
    "performances": [("rendu_carte_ms", N_("Rendu d'une carte (ms, médiane)")), ("rendu_carte_max_ms", N_("Rendu d'une carte (ms, le plus lent)")),
                     ("rendu_carte_essais", N_("Rendus mesurés")), ("dessin_ms", N_("Dessin d'une image plein écran (ms, médiane)")),
                     ("dessin_zone", N_("Zone de dessin mesurée"))],
    "consentement": [("commandes", N_("Commandes lancées"))],
}

# Ce qui n'existe pas sur un système (affiché « sans objet » plutôt que « indisponible » : une lecture qui a échoué est une autre information).
SANS_OBJET = {
    "win32": {"cpu.frequence_mhz", "cpu.frequence_max_mhz", "cpu.gouverneur", "systeme.session"},
    "linux": {"gpu.preference_appli", "processus.mode_efficacite", "cpu.frequence_base_mhz", "alimentation.plan", "alimentation.plan_nom", "alimentation.mode",
              "alimentation.economiseur"},
}
ETATS_COMMANDE = {"lancee": N_("lancée"), "refusee": N_("refusée"), "absente": N_("programme absent"), "echec": N_("échec ou délai dépassé")}


def sans_objet(plateforme: str, donnees: dict | None = None) -> set[str]:
    """Clés sans objet sur ce système (`sys.platform`) ; avec `donnees`, aussi celles qui le deviennent (pas de batterie : pas de charge)."""
    cles = set(SANS_OBJET.get("win32" if plateforme == "win32" else "linux" if plateforme.startswith("linux") else "", set()))
    if donnees and (donnees.get("alimentation") or {}).get("batterie_presente") is False:
        cles.add("alimentation.charge_pct")
    return cles


COMMANDE_DE = {"alimentation.plan_nom": "powercfg"}          # clé du rapport -> commande externe qui la renseigne


def non_demandees(donnees: dict) -> set[str]:
    """Clés qui dépendent d'une commande externe que l'utilisateur n'a pas autorisée (ou qui n'a pas tourné) : « non demandé », pas « indisponible »."""
    etats = {c.get("id"): c.get("etat") for c in (donnees.get("consentement") or {}).get("commandes") or []}
    return {cle for cle, cmd in COMMANDE_DE.items() if etats.get(cmd) == "refusee"}

VALEURS = {
    "alimentation.source": {"secteur": N_("secteur"), "batterie": N_("batterie")},
    "alimentation.plan": {"equilibre": N_("équilibré"), "economie": N_("économie d'énergie"), "performances": N_("hautes performances")},
    "alimentation.mode": {"economie": N_("meilleure autonomie"), "equilibre": N_("équilibré"), "performances_ameliorees": N_("performances améliorées"),
                          "meilleures_performances": N_("meilleures performances")},
    "gpu.preference_appli": {"systeme": N_("par défaut du système"), "economie": N_("économie d'énergie"), "performances": N_("hautes performances")},
    "processus.mode_efficacite": {"force": N_("activé (processus bridé)"), "desactive": N_("désactivé"), "automatique": N_("automatique (géré par Windows)")},
    "fenetre.etat": {"normale": N_("normale"), "maximisee": N_("maximisée"), "plein_ecran": N_("plein écran"), "reduite": N_("réduite")},
    "alimentation.bridage": {"oui": N_("oui"), "non": N_("non"), "inconnu": N_("inconnu")},
}

RAISONS = {
    "batterie": N_("sur batterie"),
    "economiseur": N_("économiseur de batterie actif"),
    "plan_economie": N_("plan d'alimentation « économie d'énergie »"),
    "mode_economie": N_("mode d'alimentation « meilleure autonomie »"),
    "processus_bride": N_("processus en mode efficacité"),
    "gouverneur_powersave": N_("gouverneur de fréquence « powersave »"),
}


def cles(section: str | None = None) -> list[str]:
    """Toutes les clés « section.cle » (ou celles d'une section)."""
    return [f"{s}.{c}" for s, _ in SECTIONS if section in (None, s) for c, _ in CHAMPS.get(s, [])]


def vide() -> dict:
    """Rapport complet dont toutes les valeurs sont `None`."""
    return {s: {c: None for c, _ in CHAMPS.get(s, [])} for s, _ in SECTIONS}


def remplir(base: dict, plat: dict) -> dict:
    """Pose les valeurs d'un dictionnaire plat « section.cle » dans le rapport ; les clés inconnues sont ignorées (le schéma reste celui du rapport)."""
    for cle, valeur in plat.items():
        section, _, champ = cle.partition(".")
        if section in base and champ in base[section]:
            base[section][champ] = valeur
    return base
