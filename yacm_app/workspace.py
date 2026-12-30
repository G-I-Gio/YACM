"""Espace de travail de l'application : pack actif, projets (decks), cartes, configuration et ressources de l'utilisateur.

Remplace le `Data` de la V3.6. Les données de jeu (types, styles, nœuds, images, polices, tables) viennent d'un pack
(yacm_engine.Pack) ; ce fichier ne connaît aucun jeu.

La classe `Workspace` est assemblée ici ; chaque responsabilité a son fichier dans `yacm_app/espace/` (packs, ressources, types_carte, cartes, sessions, projets, series, historique).

    <racine>/PACKS/<id>/            packs livrés
    <racine>/DATA/LANG/             langues de l'interface
    USERDATA/config.json            réglages
    USERDATA/PROJETS/<projet>/      un projet = un deck (deck.json + cartes .yacmcard)
    USERDATA/EXPORTS/               planches exportées
    USERDATA/PACKS/<id>/            packs installés par l'utilisateur (importés, ou installés depuis un fichier)
    USERDATA/DONNEES/<id>/          ajouts de l'utilisateur à un pack : images/, styles/, degrades/, couleurs/, mentions/, polices/
    USERDATA/.cache/embarques/      packs extraits de fichiers .yacmcard / .yacmdeck
"""
from __future__ import annotations

import os
from pathlib import Path

from yacm_engine import Pack
from yacm_engine.journal import Journal

from .espace.cartes import CartesMixin
from .espace.commun import (CARD_EXT, CARD_EXTS, CATEGORIES, DECK_EXT, DECK_EXTS, DEC_Y, IMG_EXTS, MARGE_W, ROOT, TEXTE_H, TEXTE_L, TEXTE_MARGE_W, _log, deep_merge, read_json,
                            slugify, write_json)
from .espace.historique import HistoriqueMixin
from .espace.packs import PacksMixin
from .espace.annotations_degrades import AnnotationsDegradesMixin
from .espace.palettes import PalettesMixin
from .espace.profils import ProfilsMixin
from .espace.projets import ProjetsMixin
from .espace.import_cartes import ImportCartesMixin
from .espace.references import ReferencesMixin
from .espace.ressources import RessourcesMixin
from .espace.series import SeriesMixin
from .espace.sessions import SessionsMixin
from .espace.types_carte import TypesMixin
from .secours import Secours

__all__ = ["CARD_EXT", "CARD_EXTS", "CATEGORIES", "DECK_EXT", "DECK_EXTS", "DEC_Y", "IMG_EXTS", "MARGE_W", "ROOT", "TEXTE_H", "TEXTE_L", "TEXTE_MARGE_W", "Workspace",
           "deep_merge", "read_json", "slugify", "write_json"]


class Workspace(PacksMixin, RessourcesMixin, ReferencesMixin, PalettesMixin, AnnotationsDegradesMixin, ProfilsMixin, TypesMixin, CartesMixin, SessionsMixin, ProjetsMixin, ImportCartesMixin, SeriesMixin, HistoriqueMixin):
    """Accès centralisé : pack actif + dossier de l'utilisateur."""

    SCHEMA_CONFIG = 1                                  # version de config.json (absente = 1) ; ETAPES_CONFIG : {n: fonction n -> n+1}
    SCHEMA_DECK = 1                                    # idem pour deck.json
    ETAPES_CONFIG: dict = {}
    ETAPES_DECK: dict = {}
    DECK_DEFAULT = {"ordre": [], "grille": {"lignes": 7, "colonnes": 10, "fond": "#000000", "limite_tts": True, "planches_multiples": True}}

    def __init__(self, root=None, user=None, pack_id: str | None = None):
        self.serie_portee = None            # « ne plus me rappeler » (série) pour la session
        self.sur_propagation = None          # rappel (la fenêtre) appelé avec l'identifiant d'un dégradé dont les cartes viennent d'être mises à jour
        self.apres_ouverture_projet = None   # rappel (la fenêtre) appelé quand un projet vient d'être ouvert
        self.journal = Journal()
        self.root = Path(root or os.environ.get("YACM_ROOT") or ROOT)
        self.user = Path(user or os.environ.get("YACM_USERDATA") or (self.root / "USERDATA"))
        for sub in ("PROJETS", "EXPORTS", "LANG", "PACKS"):
            (self.user / sub).mkdir(parents=True, exist_ok=True)
        self.errors: list[str] = []
        self.avertissements: list[str] = []    # messages à montrer à l'utilisateur (ex. deck.json illisible sauvegardé) ; l'interface les vide
        self.pack: Pack | None = None
        self.embedded_from: Path | None = None        # fichier dont on utilise le pack embarqué (lecture seule, provisoire)
        self.mention_cats: list[dict] = []
        self.project: Path | None = None               # démarrage vide : aucun deck rouvert tout seul (voir « Récents »)
        self.session: dict | None = None               # fichier ouvert, provisoire (voir « sessions temporaires » plus bas)
        self.secours = Secours(self.user)
        if self.secours.principale:                      # une autre instance en cours : on ne touche pas à sa session (TEMP)
            self._purge_temp()
            try:
                self.purger_corbeille()
            except Exception:
                _log.exception("purge de la corbeille")
        self._migrate_overlay()
        want = pack_id or self.config().get("pack")
        self.open_pack(want if want in self.available_packs() else next(iter(self.available_packs()), None))
