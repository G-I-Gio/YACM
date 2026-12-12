"""Titre de la section de l'onglet Style où se range un réglage."""
from __future__ import annotations

import re

from yacm_engine.i18n import tr, tr_modele

NOM_PAR_WIDGET = {"peinture": "Couleur", "police": "Police", "taille_auto": "Taille"}      # réglage nommé d'après l'élément seul : on dit ce qu'il règle
SUFFIXE_NOM = re.compile(r"\s*[–—-]\s*\{nom\}$")


def titre_section(win, inst: dict, st: dict, sections: dict) -> str:
    """Éditeur de type : une section par élément (tous ses réglages ensemble). Cartes : une section par sorte de réglage (couleurs, polices, tailles…)."""
    if getattr(win, "editeur", None):
        return inst["nom"]
    return st.get("section") or sections.get(st.get("perso") or st["widget"]) or st.get("libelle", inst["nom"])


def libelle_champ(win, spec: dict, nom: str) -> str:
    """Libellé d'un réglage. Éditeur de type : la section porte déjà le nom de l'élément, on ne le répète pas (« Contour », pas « Contour – Titre »)."""
    lib = spec.get("libelle", "{nom}")
    if getattr(win, "editeur", None):
        court = NOM_PAR_WIDGET.get(spec.get("widget"), "") if lib == "{nom}" else SUFFIXE_NOM.sub("", lib) if SUFFIXE_NOM.search(lib) else ""
        if court:
            return tr_modele(court, nom)
    return tr(nom) if lib == "{nom}" else tr_modele(lib, tr(nom))
