"""Réglages d'impression d'un PDF : les clés connues, leur répartition en sections de profil et leur validation.

Les réglages sont un dictionnaire à plat (ceux que la fenêtre d'impression mémorise dans config.json, puis dans le deck). Un *profil* (voir
`profils_pdf`) en reprend une partie, rangée en sections : carte, papier, repères, calage. Ce module est la seule définition des clés : le profil, la
fenêtre et la mémoire des réglages s'appuient dessus.

Le fichier peut avoir été modifié à la main ou venir d'une autre version : une valeur de mauvais type (texte à la place d'un nombre, liste trop courte,
`Infinity`…) est simplement retirée, et la fenêtre prend alors sa valeur par défaut."""
from __future__ import annotations

from .nombres import fini as _nombre

# Section de profil -> clés de réglage. Une clé appartient à une seule section.
SECTIONS = {
    "carte": ("taille_mm", "fond_perdu_mm", "bord_blanc_mm", "bord_mode", "bord_cotes_mm", "bord_hv_mm", "visuel_arrondi", "visuel_rayon_mm", "coins",
              "rayon_coin_mm", "dpi", "mode_fond", "couleur"),
    "papier": ("format", "page", "page_mm", "marge_mm", "orientation", "retournement", "pli", "ecart_pli_mm"),
    "reperes": ("reperes", "reperes_mode", "reperes_faces", "reperes_prolonger"),
    "calage": ("calage", "calage_mm"),
}
HORS_PROFIL = ("dossier_png", "source_dos", "dos_projet")        # choix du deck (dos, dossier d'images), jamais un réglage de profil

NOMBRES = ("fond_perdu_mm", "visuel_rayon_mm", "rayon_coin_mm", "marge_mm", "ecart_pli_mm", "dpi")
LISTES = {"taille_mm": 2, "page_mm": 2, "calage_mm": 2, "bord_cotes_mm": 4, "bord_hv_mm": 2}      # clé : nombre de valeurs attendu
TEXTES = ("dossier_png", "couleur", "format", "source_dos", "coins", "mode_fond", "page", "orientation", "retournement", "pli", "reperes_mode",
          "reperes_faces", "bord_mode")
LOGIQUES = ("visuel_arrondi", "reperes", "calage", "reperes_prolonger")

SECTION_DE = {cle: section for section, cles in SECTIONS.items() for cle in cles}



def valide(cle: str, v) -> bool:
    """La valeur `v` convient-elle à la clé `cle` ? (une clé inconnue est acceptée : elle vient peut-être d'une version plus récente)"""
    if cle in NOMBRES:
        return _nombre(v)
    if cle in LISTES:
        return isinstance(v, (list, tuple)) and len(v) == LISTES[cle] and all(_nombre(x) for x in v)
    if cle == "bord_blanc_mm":
        return _nombre(v) or (isinstance(v, (list, tuple)) and len(v) == 4 and all(_nombre(x) for x in v))
    if cle == "dos_projet":
        return v is None or isinstance(v, str)
    if cle in TEXTES:
        return isinstance(v, str)
    return isinstance(v, bool) if cle in LOGIQUES else True


def nettoyer(cfg) -> dict:
    """Copie de `cfg` sans les valeurs de mauvais type ; autre chose qu'un dictionnaire = aucun réglage."""
    return {k: v for k, v in cfg.items() if isinstance(k, str) and valide(k, v)} if isinstance(cfg, dict) else {}
