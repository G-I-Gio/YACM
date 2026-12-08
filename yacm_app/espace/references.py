"""Les cartes du projet qui référencent un dégradé de l'utilisateur : les compter, les mettre à jour quand il change."""
from __future__ import annotations

import copy
import uuid
import zipfile
from pathlib import Path

from yacm_engine import conflits_palettes, references_palettes as refs
from yacm_engine.i18n import tr

from .commun import _log, slugify, write_json

ERREURS_CARTE = (ValueError, OSError, KeyError, zipfile.BadZipFile)


class ReferencesMixin:
    """Cartes du projet ouvert liées à un de mes dégradés (clé `ref` de leur peinture)."""

    def cartes_utilisant(self, ref: str) -> list:
        """Fichiers de carte du projet ouvert qui utilisent le dégradé `ref`."""
        out = []
        for f in self.card_files():
            try:
                if refs.compte(self.load_card(f), ref):
                    out.append(f)
            except ERREURS_CARTE:                             # carte illisible : elle n'utilise rien de connu
                _log.exception("lecture de %s impossible", f)
        return out

    def propager_degrade(self, did: str) -> int:
        """Met à jour, dans les cartes du projet ouvert, les repères du dégradé `did` (tel qu'il est maintenant dans la bibliothèque) ; renvoie le nombre de cartes réécrites."""
        peinture = self.peinture_degrade(did)
        n = 0
        for f in self.card_files() if peinture else []:
            try:
                card = self.load_card(f)
                if refs.remplacer(card, did, peinture):
                    self.save_card(card, f)
                    n += 1
            except ERREURS_CARTE:
                _log.exception("propagation vers %s impossible", f)
        if peinture and self.sur_propagation:
            try:
                self.sur_propagation(did)                      # la carte ouverte et la galerie se mettent à jour
            except Exception:
                _log.exception("rafraîchissement après propagation en échec")
        return n

    # ------------------------------------------------------------------ conflits à l'ouverture d'un projet
    def notifier_ouverture(self) -> None:
        """Un projet ou un deck de fichier vient d'être ouvert : la fenêtre y règle ce qu'il faut demander (conflits de dégradés…)."""
        if self.apres_ouverture_projet:
            try:
                self.apres_ouverture_projet()
            except Exception:                                  # une question de la fenêtre qui échoue ne doit pas empêcher l'ouverture
                _log.exception("rappel d'ouverture en échec")

    def conflits_degrades(self) -> list[dict]:
        """Dégradés dont le projet ouvert porte une autre version que la mienne (voir `conflits_palettes`)."""
        return conflits_palettes.conflits(self.degrades)

    def resoudre_conflit_degrade(self, did: str, choix: str) -> None:
        """`choix` : « miens » (ma version prend la place dans le projet et ses cartes), « fichier » (la version du fichier remplace la mienne),
        « deux » (la version du fichier reste à part, ses cartes n'ont plus de lien avec la mienne)."""
        c = next((x for x in self.conflits_degrades() if x["id"] == did), None)
        if c is None or choix not in conflits_palettes.CHOIX:
            return
        copie = Path(c["fichier"]["_chemin"]) if self.project and c["fichier"].get("_chemin") else None            # le fichier du projet lui-même (son nom n'est pas forcément l'identifiant)
        if choix == "miens":
            if copie:
                copie.unlink(missing_ok=True)
            self.pack.reload()
            self.copier_degrade_dans_projet(did)
            self.propager_degrade(did)
        elif choix == "fichier":
            self._sauver_degrade({"stops": c["fichier"]["stops"]}, c["fichier"].get("nom", did), did)
        else:
            self._garder_les_deux(did, c["fichier"], copie)

    def _garder_les_deux(self, did: str, fichier: dict, copie: Path | None) -> None:
        """La version du fichier devient une entrée « du fichier » sous un autre identifiant ; ses cartes la gardent mais ne suivent plus la mienne."""
        if copie is None:
            return
        nouveau = f"{slugify(fichier.get('nom', did)) or 'degrade'}-{uuid.uuid4().hex[:6]}"
        nom = tr("{n} (fichier)", n=fichier.get("nom", did))
        write_json(copie.with_name(f"{nouveau}.json"), {"id": nouveau, "nom": nom, "ordre": fichier.get("ordre", 500), "stops": copy.deepcopy(fichier["stops"])})
        copie.unlink(missing_ok=True)
        for f in self.cartes_utilisant(did):
            card = self.load_card(f)
            refs.detacher_partout(card, did)
            self.save_card(card, f)
        self.pack.reload()
