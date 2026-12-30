"""Import de cartes dans le deck ouvert : un ou plusieurs .yacmcard, ou les cartes d'un .yacmdeck, ajoutés à la suite (rien n'est ouvert, rien n'est remplacé)."""
from __future__ import annotations

import zipfile
import zlib
from pathlib import Path

from yacm_engine import fichiers, ressources_fichier
from yacm_engine.carte_saine import assainir
from yacm_engine.i18n import tr

from .commun import slugify

# FichierInvalide est une ValueError ; les autres : archive abîmée (CRC, flux compressé tronqué), compression ou chiffrement non pris en charge
ERREURS_LECTURE = (ValueError, OSError, zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError)


class ImportCartesMixin:
    """Ajoute à la suite du deck ouvert les cartes de fichiers .yacmcard / .yacmdeck."""

    def _cartes_du_fichier(self, path: Path) -> list[dict]:
        """Cartes d'un fichier, dans l'ordre du deck pour un .yacmdeck. Le fichier doit avoir été fait pour le pack actif."""
        data = fichiers.read(path, self.pack)
        pack = data.get("pack")
        pid = pack.get("id") if isinstance(pack, dict) else None
        if pid and self.pack is not None and pid != self.pack.id:
            raise ValueError(tr("fait avec le pack « {p} » (pack actif : « {a} »)", p=str(pid)[:40], a=self.pack.id))
        if data.get("genre") == "deck":
            cartes, deck = data.get("cartes"), data.get("deck")
            if not isinstance(cartes, dict):
                raise ValueError(tr("deck sans cartes lisibles"))
            ordre = deck.get("ordre") if isinstance(deck, dict) else None
            ordre = list(dict.fromkeys(n for n in ordre if isinstance(n, str) and n in cartes)) if isinstance(ordre, list) else []
            return [cartes[n] for n in ordre + [n for n in sorted(cartes) if n not in ordre]]
        if not isinstance(data.get("carte"), dict):
            raise ValueError(tr("carte illisible"))
        return [data["carte"]]


    def _ajouter_carte_importee(self, carte: dict) -> Path:
        """Une copie de la carte (nouvel identifiant, hors série : la série d'origine n'existe pas dans ce deck) entre à la fin du deck."""
        if not isinstance(carte, dict):
            raise ValueError(tr("carte illisible"))
        if not isinstance(carte.get("type"), str) or carte["type"] not in self.types:
            raise ValueError(tr("type de carte inconnu dans ce pack : {t}", t=str(carte.get("type"))[:40]))
        c = assainir(self.copie_de(carte), self.pack)               # structure inattendue (fichier abîmé ou fait à la main) : champs écartés
        c.pop("serie", None)
        chemin = fichiers.nom_libre(self.project, slugify(self.card_title(c)))
        self.save_card(c, chemin)
        return chemin


    def importer_cartes(self, paths) -> dict:
        """Ajoute à la suite du deck ouvert les cartes de ces fichiers ; un fichier illisible ou refusé n'empêche pas les autres.
        Les ressources du fichier absentes du pack (images, polices, dégradés) rejoignent celles du projet, sans jamais remplacer l'une des vôtres : une image homonyme différente est
        copiée sous un autre nom (les cartes importées la suivent), une police ou un dégradé homonyme différent laisse le vôtre. Une seule opération annulable.
        Renvoie {"cartes": nombre ajouté, "fichiers": nombre de fichiers lus, "erreurs": [« fichier : raison »], "chemins": [cartes créées],
        "renommees": [images copiées sous un autre nom], "conservees": [ressources locales gardées]}."""
        if self.project is None:
            raise ValueError(tr("Aucun deck ouvert."))
        bilan = {"cartes": 0, "fichiers": 0, "erreurs": [], "chemins": [], "renommees": [], "conservees": []}
        with self.journaled(tr("Import de cartes"), None, min_cards=1):
            for p in map(Path, paths):
                try:
                    cartes = self._cartes_du_fichier(p)
                    res = ressources_fichier.extraire(p, self.project / "ressources", self.pack)
                except ERREURS_LECTURE as exc:
                    bilan["erreurs"].append(f"{p.name} : {exc}")
                    continue
                bilan["fichiers"] += 1
                bilan["renommees"] += list(res["renommes"].values())
                bilan["conservees"] += res["conserves"]
                if res["renommes"]:                                         # image de même nom que l'une des vôtres, autre contenu : copie renommée, les cartes importées la suivent
                    cartes = [ressources_fichier.remplacer_chaines(c, res["renommes"]) for c in cartes]
                for carte in cartes:
                    try:
                        bilan["chemins"].append(self._ajouter_carte_importee(carte))
                        bilan["cartes"] += 1
                    except ERREURS_LECTURE as exc:
                        bilan["erreurs"].append(f"{p.name} : {exc}")
        self.apply_layers()
        return bilan
