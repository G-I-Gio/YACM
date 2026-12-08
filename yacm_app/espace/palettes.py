"""Gestion des dégradés et des couleurs nommées (fenêtre « Dégradés et couleurs ») : ce que l'on peut faire de chaque entrée, et pourquoi pas."""
from __future__ import annotations

from pathlib import Path

from yacm_engine import degrades_csv, droits_palettes
from yacm_engine import recherche_palette as rech
from yacm_engine.i18n import tr

GENRES = ("degrades", "couleurs")


class PalettesMixin:
    """Actions de gestion sur les entrées de la palette : un refus s'explique toujours (texte affiché sous la liste)."""

    def entrees_palette(self, genre: str) -> list[tuple[str, dict]]:
        """Entrées d'un genre (« degrades » ou « couleurs »), dans l'ordre d'affichage."""
        return list((self.degrades if genre == "degrades" else self.couleurs_nommees).items())

    def raison_refus(self, genre: str, action: str, ident: str | None = None) -> str | None:
        """None si l'action est permise, sinon la raison en toutes lettres. `action` : nouveau, dupliquer, modifier, renommer, supprimer."""
        if action in ("nouveau", "dupliquer") and not self.peut_ajouter(genre):
            return tr("Ce pack n'autorise pas d'ajouter des dégradés.") if genre == "degrades" else tr("Ce pack n'autorise pas d'ajouter des couleurs.")
        if action == "nouveau":
            return None
        entree = dict(self.entrees_palette(genre)).get(ident) if ident else None
        if entree is None:
            return tr("Choisissez d'abord une entrée.")
        return self._refus_entree(genre, action, entree)

    @staticmethod
    def _refus_entree(genre: str, action: str, entree: dict) -> str | None:
        if action == "dupliquer":
            return None
        origine = entree.get("_origine")
        if origine == "USERDATA":
            return None
        if origine == "FICHIER":
            return tr("Cette entrée vient du fichier ouvert : dupliquez-la pour la garder.")
        if action == "modifier" and genre == "degrades" and not droits_palettes.est_modifiable(entree):
            return tr("Cette entrée est verrouillée par le pack.")
        return tr("Une entrée du pack ne se modifie pas : dupliquez-la.")

    def dupliquer_entree(self, genre: str, ident: str) -> str:
        """Copie une entrée (du pack, du fichier ou à moi) dans « mes » entrées, sous le nom « … (copie) » ; renvoie le nouvel identifiant."""
        refus = self.raison_refus(genre, "dupliquer", ident)
        if refus:
            raise PermissionError(refus)
        e = dict(self.entrees_palette(genre))[ident]
        base = e.get("nom", ident)
        nom = rech.nom_libre(dict(self.entrees_palette(genre)), base, tr("{n} (copie)"), tr("{n} (copie {k})"))
        if genre == "degrades":
            return self.save_degrade({"stops": e["stops"]}, nom, meta={"groupe": e.get("groupe"), "tags": e.get("tags")})
        return self.save_couleur(e["couleur"], nom)

    def modifier_couleur(self, cid: str, couleur: str) -> None:
        """Change la couleur d'une de mes couleurs nommées (les cartes qui l'utilisent gardent la leur)."""
        refus = self.raison_refus("couleurs", "modifier", cid)
        if refus:
            raise PermissionError(refus)
        self.save_couleur(couleur, self.couleurs_nommees[cid].get("nom", cid), cid)

    # ------------------------------------------------------------------ import / export CSV de dégradés
    def exporter_degrades_csv(self, chemin, origines: tuple[str, ...] = ("USERDATA",), idents: list[str] | None = None) -> int:
        """Écrit dans un CSV les dégradés choisis (`idents`, de n'importe quelle origine) ou, à défaut, ceux des origines données
        (« DATA » : le pack, « USERDATA » : les miens) ; renvoie leur nombre."""
        lot = [{"nom": e.get("nom", i), "stops": e["stops"]} for i, e in self.degrades.items() if (i in idents if idents is not None else e.get("_origine") in origines)]
        Path(chemin).write_text(degrades_csv.ecrire(lot), encoding="utf-8-sig", newline="")
        return len(lot)

    def lire_degrades_csv(self, chemin) -> tuple[list[dict], list[str]]:
        """Dégradés d'un CSV, prêts à choisir (`[{"nom", "stops", "deja"}]` ; `deja` : déjà à moi, mêmes couleurs) et les messages des lignes invalides."""
        brut = Path(chemin).read_bytes()[:degrades_csv.MAX_OCTETS + 1]       # jamais plus que ce qu'on accepte de lire
        try:
            texte = brut.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                texte = brut.decode("cp1252")                  # fichier enregistré par un tableur en codage Windows
            except UnicodeDecodeError:
                raise ValueError(tr("fichier illisible : ce n'est pas du texte (UTF-8 ou Windows)")) from None
        lus, erreurs = degrades_csv.lire(texte)
        return [{**d, "deja": self._deja_a_moi(d)} for d in lus], erreurs

    def importer_degrades(self, lus: list[dict], conflit: str = "renommer") -> dict:
        """Ajoute à mes dégradés ceux de `lus` (voir `lire_degrades_csv`). Un dégradé déjà à moi (mêmes couleurs, même nom ou ce nom suivi d'une parenthèse : « … (importé) ») est ignoré.
        Un autre qui porte un nom déjà pris selon `conflit` : « renommer » (défaut) l'ajoute sous « … (importé) », « remplacer » écrase le mien du même nom,
        « ignorer » le laisse de côté. Un nom pris par un dégradé du pack ou du fichier est toujours renommé (on ne remplace pas ces entrées).
        Renvoie {"ajoutes", "ignores", "remplaces"} ; PermissionError si le pack interdit d'ajouter des dégradés."""
        refus = self.raison_refus("degrades", "nouveau")
        if refus:
            raise PermissionError(refus)
        ajoutes = ignores = remplaces = 0
        for d in lus:
            mien, verrou = rech.nom_pris(self.degrades, d["nom"])
            if self._deja_a_moi(d) or (mien and not verrou and conflit == "ignorer"):
                ignores += 1
                continue
            remplace = bool(mien) and not verrou and conflit == "remplacer"
            nom = d["nom"] if remplace or not (mien or verrou) else self._nom_libre_degrade(d["nom"])
            self.save_degrade({"stops": d["stops"]}, nom, remplacer=remplace)
            ajoutes, remplaces = ajoutes + (not remplace), remplaces + remplace
        return {"ajoutes": ajoutes, "ignores": ignores, "remplaces": remplaces}

    def importer_degrades_csv(self, chemin) -> dict:
        """Tout un CSV d'un coup : {"ajoutes", "ignores", "erreurs"} (voir `lire_degrades_csv` et `importer_degrades`)."""
        refus = self.raison_refus("degrades", "nouveau")
        if refus:
            raise PermissionError(refus)
        lus, erreurs = self.lire_degrades_csv(chemin)
        return {**self.importer_degrades(lus), "erreurs": erreurs}

    def supprimer_entrees(self, genre: str, idents: list[str]) -> int:
        """Supprime plusieurs de mes entrées d'un coup ; celles qu'on ne peut pas supprimer (pack, fichier) sont laissées. Renvoie le nombre supprimé."""
        n = 0
        for ident in idents:
            if self.raison_refus(genre, "supprimer", ident) is None:
                (self.supprimer_degrade if genre == "degrades" else self.supprimer_couleur)(ident)
                n += 1
        return n

    def _mes_degrades(self) -> list[dict]:
        return [e for e in self.degrades.values() if e.get("_origine") == "USERDATA"]

    def _deja_a_moi(self, d: dict) -> bool:
        cle, nom = self._cle_stops(d["stops"]), rech.normaliser(d["nom"])
        return any(self._cle_stops(e["stops"]) == cle and (rech.normaliser(e.get("nom")) == nom or rech.normaliser(e.get("nom")).startswith(nom + " (")) for e in self._mes_degrades())

    def _nom_libre_degrade(self, nom: str) -> str:
        return rech.nom_libre(self.degrades, nom, tr("{n} (importé)"), tr("{n} (importé {k})"))
