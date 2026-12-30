"""Import de cartes dans le deck ouvert : un ou plusieurs .yacmcard, ou les cartes d'un .yacmdeck, ajoutés à la suite (rien n'est ouvert, rien n'est remplacé)."""
from __future__ import annotations

import zipfile
from pathlib import Path

from yacm_engine import fichiers
from yacm_engine.i18n import tr

from .commun import slugify

ERREURS_LECTURE = (ValueError, OSError, zipfile.BadZipFile)       # FichierInvalide est une ValueError


class ImportCartesMixin:
    """Ajoute à la suite du deck ouvert les cartes de fichiers .yacmcard / .yacmdeck."""

    def _cartes_du_fichier(self, path: Path) -> list[dict]:
        """Cartes d'un fichier, dans l'ordre du deck pour un .yacmdeck. Le fichier doit avoir été fait pour le pack actif."""
        data = fichiers.read(path, self.pack)
        pid = (data.get("pack") or {}).get("id")
        if pid and self.pack is not None and pid != self.pack.id:
            raise ValueError(tr("fait avec le pack « {p} » (pack actif : « {a} »)", p=pid, a=self.pack.id))
        if data.get("genre") == "deck":
            cartes = data.get("cartes") or {}
            ordre = [n for n in (data.get("deck") or {}).get("ordre", []) if n in cartes]
            return [cartes[n] for n in ordre + [n for n in sorted(cartes) if n not in ordre]]
        return [data["carte"]]


    def _ajouter_carte_importee(self, carte: dict) -> Path:
        """Une copie de la carte (nouvel identifiant, hors série : la série d'origine n'existe pas dans ce deck) entre à la fin du deck."""
        if carte.get("type") not in self.types:
            raise ValueError(tr("type de carte inconnu dans ce pack : {t}", t=carte.get("type")))
        c = self.copie_de(carte)
        c.pop("serie", None)
        chemin = fichiers.nom_libre(self.project, slugify(self.card_title(c)))
        self.save_card(c, chemin)
        return chemin


    def importer_cartes(self, paths) -> dict:
        """Ajoute à la suite du deck ouvert les cartes de ces fichiers ; un fichier illisible ou refusé n'empêche pas les autres.
        Les ressources du fichier absentes du pack (images, polices, dégradés) rejoignent celles du projet. Une seule opération annulable.
        Renvoie {"cartes": nombre ajouté, "fichiers": nombre de fichiers lus, "erreurs": [« fichier : raison »], "chemins": [cartes créées]}."""
        if self.project is None:
            raise ValueError(tr("Aucun deck ouvert."))
        bilan = {"cartes": 0, "fichiers": 0, "erreurs": [], "chemins": []}
        with self.journaled(tr("Import de cartes"), None, min_cards=1):
            for p in map(Path, paths):
                try:
                    cartes = self._cartes_du_fichier(p)
                    fichiers.extract_assets(p, self.project / "ressources", self.pack)
                except ERREURS_LECTURE as exc:
                    bilan["erreurs"].append(f"{p.name} : {exc}")
                    continue
                bilan["fichiers"] += 1
                for carte in cartes:
                    try:
                        bilan["chemins"].append(self._ajouter_carte_importee(carte))
                        bilan["cartes"] += 1
                    except ERREURS_LECTURE as exc:
                        bilan["erreurs"].append(f"{p.name} : {exc}")
        self.apply_layers()
        return bilan
