"""Profils d'export PDF de l'utilisateur : lecture de la bibliothèque (pack, mes profils, fichier ouvert), création, duplication, suppression.

La logique (format, sections, couches, droits) est dans `yacm_engine` (`profils_pdf`, `bibliotheque_profils`) ; ici, seulement ce qui touche au poste."""
from __future__ import annotations

import copy
import logging
import secrets
from pathlib import Path

from yacm_engine import bibliotheque_profils as bib, conflits_palettes, profils_pdf
from yacm_engine.i18n import tr

from .commun import slugify, write_json

_log = logging.getLogger("yacm")


class ProfilsMixin:
    def profils_pdf(self) -> dict[str, dict]:
        """Tous les profils d'export PDF utilisables, {identifiant: profil}, du pack, de l'utilisateur et du fichier ouvert."""
        biblio, erreurs = bib.charger(self.pack)
        for e in erreurs:
            _log.warning("%s", e)
        return biblio

    def peut_ajouter_profil_pdf(self) -> bool:
        """Le pack laisse-t-il l'utilisateur créer ses propres profils d'export PDF ?"""
        return bib.droit_ajouter(self.pack.manifest if self.pack else {})

    def _dossier_profils(self) -> Path:
        return Path(self.pack.user) / bib.DOSSIER

    def _id_profil_libre(self, nom: str) -> str:
        base, pris = slugify(nom) or "profil", self.profils_pdf()
        while True:
            pid = f"{base}-{secrets.token_hex(3)}"
            if pid not in pris and not (self._dossier_profils() / f"{pid}.json").exists():
                return pid

    def save_profil_pdf(self, nom: str, sections: dict, pid: str | None = None, ordre: int = 1000) -> str:
        """Enregistre un profil dans « mes profils » : un nouveau (identifiant généré) ou, avec `pid`, le remplacement d'un des miens. Renvoie son identifiant.
        Lève PermissionError si c'est une création et que le pack l'interdit, ValueError si `sections` ne contient aucun réglage valable."""
        existant = self.profils_pdf().get(pid) if pid else None
        mien = existant is not None and existant.get("_origine") == "USERDATA"
        if not mien and not self.peut_ajouter_profil_pdf():
            raise PermissionError(tr("Ce pack ne permet pas de créer ses propres profils d'impression."))
        chemin = Path(existant["_chemin"]) if mien and existant else self._dossier_profils() / f"{self._id_profil_libre(nom)}.json"
        ident = existant["_id_fichier"] if mien and existant and existant.get("_id_fichier") else chemin.stem            # l'identifiant écrit dans le fichier ne change pas
        p = profils_pdf.profil({"id": ident, "nom": nom, "ordre": ordre, "sections": sections}, chemin.stem)
        if p is None:
            raise ValueError(tr("Aucun réglage à enregistrer dans ce profil."))
        write_json(chemin, {k: p[k] for k in ("id", "nom", "genre", "ordre", "sections")})
        return pid if mien and pid else chemin.stem

    def dupliquer_profil_pdf(self, pid: str) -> str:
        """Copie un profil (du pack, du fichier ou à moi) dans « mes profils », sous le nom « … (copie) » ; renvoie le nouvel identifiant."""
        p = self.profils_pdf().get(pid)
        if p is None:
            raise KeyError(pid)
        return self.save_profil_pdf(tr("{n} (copie)", n=p["nom"]), p["sections"], ordre=p["ordre"])

    def supprimer_profil_pdf(self, pid: str) -> bool:
        """Supprime un de mes profils ; ceux du pack ou d'un fichier ne se suppriment pas (renvoie False)."""
        p = self.profils_pdf().get(pid)
        if p is None or p.get("_origine") != "USERDATA" or not p.get("_chemin"):
            return False
        Path(p["_chemin"]).unlink(missing_ok=True)
        return True

    # ------------------------------------------------------------------ gestion (fenêtre « Profils d'impression »)
    def raison_refus_profil(self, action: str, pid: str | None = None, biblio: dict | None = None) -> str | None:
        """None si l'action (dupliquer, renommer, supprimer, exporter, importer) est permise maintenant, sinon la raison en toutes lettres.
        `biblio` : la bibliothèque déjà lue, pour ne pas la relire à chaque question (fenêtre de gestion)."""
        if action == "importer" or action == "dupliquer":
            if not self.peut_ajouter_profil_pdf():
                return tr("Ce pack n'autorise pas d'ajouter des profils d'impression.")
        p = (biblio if biblio is not None else self.profils_pdf()).get(pid) if pid else None
        if action == "importer":
            return None
        if p is None:
            return tr("Choisissez d'abord un profil.")
        if action in ("dupliquer", "exporter") or p.get("_origine") == "USERDATA":
            return None
        return tr("Ce profil vient du fichier ouvert : dupliquez-le pour le garder.") if p.get("_origine") == "FICHIER" else tr("Un profil du pack ne se modifie pas : dupliquez-le.")

    def renommer_profil_pdf(self, pid: str, nom: str) -> None:
        """Change le nom d'un de mes profils (les sections et l'identifiant restent)."""
        refus = self.raison_refus_profil("renommer", pid)
        if refus:
            raise PermissionError(refus)
        p = self.profils_pdf()[pid]
        self.save_profil_pdf(nom, p["sections"], pid=pid, ordre=p["ordre"])

    def exporter_profil_pdf(self, pid: str, chemin) -> None:
        """Écrit un profil (n'importe quelle origine) dans un fichier `.yacmprofil`."""
        write_json(Path(chemin), bib.vers_fichier(self.profils_pdf()[pid]))

    def importer_profil_pdf(self, chemin) -> str:
        """Ajoute à mes profils celui d'un fichier `.yacmprofil` ; renvoie son identifiant. ValueError si le fichier n'est pas un profil, PermissionError si le pack l'interdit."""
        refus = self.raison_refus_profil("importer")
        if refus:
            raise PermissionError(refus)
        p = bib.depuis_fichier(chemin)
        return self.save_profil_pdf(p["nom"], p["sections"], ordre=p["ordre"])

    # ------------------------------------------------------------------ partage : decks qui voyagent avec leurs profils
    def deck_pour_partage(self, deck: dict) -> dict:
        """Copie du deck prête à être écrite dans un fichier partagé : sans calage (personnel), avec les profils d'origine qui sont à moi ou au fichier."""
        deck = copy.deepcopy(deck)
        memo = deck.get("impression")
        if isinstance(memo, dict) and memo.get("reglages"):
            memo["reglages"], memo["origines"], profils = profils_pdf.pour_partage(memo["reglages"], memo.get("origines") or {}, self.profils_pdf())
            if profils:
                memo["profils"] = profils
        return deck

    def ecrire_profils_embarques(self, dossier: Path, deck: dict) -> dict:
        """Deck reçu : ses profils joints deviennent des fichiers `ressources/profils_pdf/` du deck (couche « fichier »), et la clé `profils` quitte le deck.json.
        Renvoie le deck sans cette clé."""
        memo = deck.get("impression")
        if not isinstance(memo, dict) or "profils" not in memo:
            return deck
        pris: set[str] = set()
        for ident, p in profils_pdf.embarques(memo["profils"]).items():
            write_json(Path(dossier) / "ressources" / bib.DOSSIER / f"{bib.nom_de_fichier(ident, pris)}.json", {k: p[k] for k in ("id", "nom", "ordre", "sections")})
        return {**deck, "impression": {k: v for k, v in memo.items() if k != "profils"}}

    # ------------------------------------------------------------------ conflits à l'ouverture d'un deck
    def conflits_profils(self) -> list[dict]:
        """Profils dont le deck ouvert porte une autre version que la mienne (ou celle du pack)."""
        return bib.conflits(self.profils_pdf())

    def resoudre_conflit_profil(self, pid: str, choix: str) -> None:
        """`choix` : « miens » (le deck garde mon profil ; la version du fichier est retirée), « fichier » (mon profil prend le contenu de celui du fichier ; un profil du pack ne
        se remplace pas : on garde les deux), « deux » (la version du fichier reste, sous un autre identifiant, et le deck la désigne)."""
        c = next((x for x in self.conflits_profils() if x["id"] == pid), None)
        if c is None or choix not in conflits_palettes.CHOIX:
            return
        mien, fichier = c["mien"], c["fichier"]
        copie = Path(fichier["_chemin"])
        if choix == "fichier" and mien.get("_origine") == "USERDATA":
            self.save_profil_pdf(fichier["nom"], fichier["sections"], pid=pid, ordre=fichier["ordre"])
        if choix == "deux" or (choix == "fichier" and mien.get("_origine") != "USERDATA"):
            nouveau = f"{slugify(fichier['nom']) or 'profil'}-{secrets.token_hex(3)}"
            write_json(copie.with_name(f"{nouveau}.json"), {"id": nouveau, "nom": tr("{n} (fichier)", n=fichier["nom"]), "ordre": fichier["ordre"], "sections": fichier["sections"]})
            self._rediriger_origines(pid, nouveau)
        copie.unlink(missing_ok=True)

    def _rediriger_origines(self, ancien: str, nouveau: str) -> None:
        """Le deck ouvert désigne `nouveau` à la place de `ancien` comme profil d'origine."""
        if self.project is None:
            return
        d = self.deck()
        origines = (d.get("impression") or {}).get("origines")
        if isinstance(origines, dict) and ancien in origines.values():
            d["impression"]["origines"] = {s: (nouveau if i == ancien else i) for s, i in origines.items()}
            self.save_deck(d)

    # ------------------------------------------------------------------ mémoire d'impression du deck
    def impression_du_deck(self) -> tuple[dict, dict] | None:
        """Réglages d'impression (à plat) et origines (section -> profil) mémorisés par le deck ouvert ; None si le deck n'en a pas encore."""
        if self.project is None:
            return None
        memo = self.deck().get("impression") or {}
        return (memo["reglages"], memo["origines"]) if memo.get("reglages") else None

    def memoriser_impression_du_deck(self, reglages: dict, origines: dict) -> None:
        """Le deck ouvert garde une copie de ses réglages d'impression et de leurs origines (sans effet quand aucun deck n'est ouvert)."""
        if self.project is None:
            return
        d = self.deck()
        d.setdefault("impression", {}).update({"reglages": reglages, "origines": origines})          # à côté des quantités par carte, qui restent
        self.save_deck(d)
