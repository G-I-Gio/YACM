"""Dégradés : favoris, récents, étiquettes et recherche (voir `yacm_engine.annotations_palette` et `recherche_palette`).
Mes dégradés portent leurs étiquettes et leur groupe dans leur fichier ; ceux du pack ou du deck (verrouillés) reçoivent mes étiquettes dans `config.json`,
qui ne part dans aucun export."""
from __future__ import annotations

from yacm_engine import annotations_palette as ann
from yacm_engine import recherche_palette as rech

CLE_CONFIG = "palette_degrades"


class AnnotationsDegradesMixin:

    def _annotations_degrades(self) -> dict:
        return ann.lire(self.config().get(CLE_CONFIG), self.degrades)

    def _ecrire_annotations_degrades(self, a: dict) -> None:
        """Écrit `a` dans la configuration en gardant les annotations des dégradés absents pour l'instant (deck fermé, pack désactivé)."""
        brut = ann.lire(self.config().get(CLE_CONFIG))
        absents = {i for i in {*brut["favoris"], *brut["recents"], *brut["etiquettes"]} if i not in self.degrades}
        tout = {"favoris": [*a["favoris"], *(i for i in brut["favoris"] if i in absents)][:ann.MAX_FAVORIS],
                "recents": [*a["recents"], *(i for i in brut["recents"] if i in absents)][:ann.MAX_RECENTS],
                "etiquettes": {**{i: t for i, t in brut["etiquettes"].items() if i in absents}, **a["etiquettes"]}}
        self.set_config(CLE_CONFIG, tout)

    def favoris_degrades(self) -> list[str]:
        return self._annotations_degrades()["favoris"]

    def recents_degrades(self) -> list[str]:
        return self._annotations_degrades()["recents"]

    def basculer_favori_degrade(self, did: str) -> bool:
        """Ajoute le dégradé à mes favoris ou l'en retire ; True s'il y est maintenant. Sans effet (False) pour un identifiant inconnu."""
        if did not in self.degrades:
            return False
        a = self._annotations_degrades()
        etat = ann.basculer_favori(a, did)
        self._ecrire_annotations_degrades(a)
        return etat

    def noter_degrade(self, did: str) -> None:
        """Ce dégradé vient d'être appliqué : il passe en tête des récents."""
        if did in self.degrades:
            a = self._annotations_degrades()
            ann.noter_recent(a, did)
            self._ecrire_annotations_degrades(a)

    def oublier_degrade(self, did: str) -> None:
        """Le dégradé est supprimé : ses favoris, récents et étiquettes personnelles s'en vont."""
        brut = ann.lire(self.config().get(CLE_CONFIG))
        ann.oublier(brut, did)
        self.set_config(CLE_CONFIG, brut)

    def _etiquettes_perso(self) -> dict:
        """Mes étiquettes sur les dégradés verrouillés (celles de mes propres dégradés sont dans leur fichier)."""
        return {i: t for i, t in self._annotations_degrades()["etiquettes"].items() if self.degrades[i].get("_origine") != "USERDATA"}

    def etiquettes_degrade(self, did: str) -> list[str]:
        e = self.degrades.get(did)
        return rech.etiquettes_de(e, self._etiquettes_perso().get(did)) if e else []

    def etiquettes_perso_degrade(self, did: str) -> list[str]:
        """Les étiquettes que l'utilisateur peut modifier : toutes celles d'un de ses dégradés, les siennes seules sur un dégradé verrouillé."""
        e = self.degrades.get(did)
        if not e:
            return []
        return rech.etiquettes_valides(e.get("tags")) if e.get("_origine") == "USERDATA" else self._etiquettes_perso().get(did, [])

    def definir_etiquettes_degrade(self, did: str, etiquettes) -> list[str]:
        """Remplace mes étiquettes sur ce dégradé ; renvoie la liste retenue (nettoyée). Un des miens : écrite dans son fichier ; un verrouillé : dans ma configuration."""
        e = self.degrades.get(did)
        if not e:
            return []
        propres = rech.etiquettes_valides(etiquettes)
        if e.get("_origine") == "USERDATA":
            self.save_degrade({"stops": e["stops"]}, e.get("nom", did), did, meta={"tags": propres})
        else:
            a = self._annotations_degrades()
            ann.definir_etiquettes(a, did, propres)
            self._ecrire_annotations_degrades(a)
        return propres

    def chercher_degrades(self, requete: str = "") -> list[str]:
        """Identifiants des dégradés qui répondent à la recherche, mes favoris d'abord (voir `recherche_palette.chercher`)."""
        a = self._annotations_degrades()
        return rech.chercher(self.degrades, requete, self._etiquettes_perso(), a["favoris"])

    def etiquettes_connues_degrades(self) -> list[tuple[str, int]]:
        return rech.etiquettes_connues(self.degrades, self._etiquettes_perso())
