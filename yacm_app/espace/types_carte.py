"""Types de carte personnels : liste, copie, éléments, versions, export et import."""
from __future__ import annotations


from pathlib import Path


from yacm_engine import styles as sty
from yacm_engine.i18n import dname


from .commun import _log, slugify


class TypesMixin:
    """Types de carte personnels : liste, copie, éléments, versions, export et import."""


    # ------------------------------------------------------------------ types personnels (copies indépendantes d'un type du pack)
    def types_perso(self) -> list[dict]:
        """Vos types : {id, nom, origine, compatible, etat (ok | indisponible), raisons, avertissements, styles (nombre)}, dans l'ordre de leur nom."""
        if not self.pack:
            return []
        return sorted(({**i, "styles": len(i["fichiers_styles"])} for i in self.pack.types_perso.values()), key=lambda i: i["nom"].lower())


    def types_copiables(self) -> list[tuple[str, str]]:
        """(identifiant, nom affiché) des types qu'on peut copier : ceux de ce pack qui sont utilisables et qui ont au moins une variante."""
        if not self.pack:
            return []
        return [(tid, dname(t)) for tid, t in self.pack.types.items() if sty.variants_of(self.pack, tid)]


    def type_signature(self, type_id: str | None) -> int:
        """Empreinte de la structure d'un type (ses blocs) : l'interface se reconstruit quand elle change, même sans changement d'identifiant."""
        import json as _j
        t = self.types.get(type_id) if self.pack else None
        return hash((_j.dumps((t or {}).get("graphe"), sort_keys=True, default=str), tuple((t or {}).get("pile") or ()), type_id in self.pack.edition, self.pack.collections_version)) if t else 0


    def est_type_perso(self, card: dict) -> bool:
        """La carte est-elle d'un de vos types (utilisable) ? Seuls ceux-là s'éditent avec l'éditeur de type."""
        i = self.pack.types_perso.get(card.get("type")) if self.pack else None
        return bool(i and i["etat"] == "ok")


    def carte_modele(self, card: dict) -> dict:
        from yacm_engine import types_perso as tp
        return tp.carte_modele(self.pack, self.card_variant(card) or self.variants_of(card["type"])[0])


    def enregistrer_modele(self, card: dict) -> None:
        from yacm_engine import types_perso as tp
        tp.enregistrer_modele(self.pack, card)
        _log.info("modèle enregistré : type %s, variante %s", card.get("type"), card.get("variante"))


    def blocs_du_type(self, type_id: str) -> list[tuple[str, str]]:
        """(identifiant, libellé) des éléments du type, dans l'ordre d'affichage des onglets (les éléments de service n'y sont pas)."""
        from yacm_engine import types_perso as tp
        t = self.pack.types[type_id]
        out = []
        for iid in tp.elements_ordonnes(self.pack, type_id):
            inst = t["graphe"][iid]
            node = self.pack.node_of(inst)
            out.append((iid, f"{inst.get('nom') or (node.nom if node else iid)}  ({iid})"))
        return out


    def fin_edition(self) -> None:
        from yacm_engine import types_perso as tp
        tp.fin_edition(self.pack)


    def lire_element(self, type_id: str, iid: str, variante: str | None = None) -> dict:
        from yacm_engine import types_perso as tp
        return tp.lire_element(self.pack, type_id, iid, variante)


    def resume_element(self, type_id: str, iid: str, variante: str | None = None) -> dict:
        from yacm_engine import types_perso as tp
        return tp.resume_element(self.pack, type_id, iid, variante)


    def regler_element(self, type_id: str, iid: str, **reglages) -> None:
        from yacm_engine import types_perso as tp
        tp.regler_element(self.pack, type_id, iid, **reglages)
        _log.info("élément %s du type %s réglé : %s", iid, type_id, ", ".join(sorted(reglages)))


    def regler_liaison(self, type_id: str, iid: str, liaison: str | None, nom: str | None = None) -> str | None:
        from yacm_engine import types_perso as tp
        return tp.regler_liaison(self.pack, type_id, iid, liaison, nom)


    def regler_options_liaison(self, type_id: str, liaison: str, **options) -> None:
        from yacm_engine import types_perso as tp
        tp.regler_options_liaison(self.pack, type_id, liaison, **options)


    def deplacer_element(self, type_id: str, iid: str, sens: int) -> bool:
        from yacm_engine import types_perso as tp
        return tp.deplacer_element(self.pack, type_id, iid, sens)


    def recettes(self) -> dict:
        from yacm_engine import recettes as rc
        return rc.charger(self.pack)


    def ajouter_element(self, type_id: str, recette_id: str, reponses: dict) -> str:
        """Ajoute au type l'élément d'une recette de la bibliothèque (une version de sécurité est faite d'abord)."""
        from yacm_engine import types_perso as tp
        iid = tp.ajouter_element(self.pack, type_id, recette_id, reponses)
        _log.info("élément ajouté au type %s : recette %s (%s)", type_id, recette_id, iid)
        return iid


    def contexte_bibliotheque(self, type_id: str) -> dict:
        """Ce que la bibliothèque propose en plus des recettes : les éléments qui peuvent servir de sélecteur (ils ont un texte en sortie) et les tables du pack."""
        from yacm_engine import types_perso as tp
        g = self.pack.types[type_id]["graphe"]
        aux = tp.auxiliaires(g)
        sel = []
        for iid, inst in g.items():
            node = self.pack.node_of(inst)
            if node is None or iid in aux or "texte" not in (node.spec.get("sorties") or {}) or node.id == "table_valeur":
                continue
            sel.append((iid, f"{inst.get('nom') or node.nom}  ({iid})"))
        return {"selecteurs": sel, "tables": self.tables_du_pack(), "collections": [(cid, c["nom"]) for cid, c in self.pack.collections_def.items()]}


    def tables_du_pack(self) -> list[tuple[str, dict]]:
        """Tables du pack (`tables/*.json` : nom, niveaux {clé: [valeurs]}) au format des tables des éléments ; colonnes nommées 1, 2, 3…"""
        import json as _j
        out = []
        d = self.pack.dir / "tables"
        for f in sorted(d.glob("*.json")) if d.is_dir() else []:
            try:
                t = _j.loads(f.read_text(encoding="utf-8"))
                niveaux = t["niveaux"]
                n = max(len(v) for v in niveaux.values())
                out.append((t.get("nom") or f.stem, {"colonnes": [str(i + 1) for i in range(n)], "lignes": [{"cle": str(k), "valeurs": list(v)} for k, v in niveaux.items()]}))
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return out


    def versions_du_type(self, type_id: str) -> list[dict]:
        from yacm_engine import types_perso as tp
        return tp.versions(self.pack, type_id)


    def restaurer_version(self, type_id: str, nom_version: str) -> None:
        from yacm_engine import types_perso as tp
        tp.restaurer(self.pack, type_id, nom_version)
        _log.info("type %s restauré à la version %s", type_id, nom_version)


    def ajouter_bloc(self, type_id: str, nom: str, genre: str = "texte") -> str:
        """Ajoute un bloc au type : « texte » (ajusté à sa zone) ou « riche » (comme Ambiance / Règles)."""
        from yacm_engine import types_perso as tp
        return tp.ajouter_bloc(self.pack, type_id, nom, genre)


    def supprimer_bloc(self, type_id: str, iid: str) -> None:
        from yacm_engine import types_perso as tp
        tp.supprimer_bloc(self.pack, type_id, iid)


    def dupliquer_type(self, type_id: str, nom: str, variante: str | None = None) -> str:
        """Copie un type (toutes ses variantes, ou la seule `variante`) sous un nouveau nom."""
        from yacm_engine import types_perso as tp
        nid = tp.dupliquer(self.pack, type_id, nom, slugify(nom), variante)
        _log.info("type personnel créé : %s (copie de %s%s)", nid, type_id, f", variante {variante}" if variante else "")
        return nid


    def supprimer_type_perso(self, type_id: str) -> int:
        from yacm_engine import types_perso as tp
        n = tp.supprimer(self.pack, type_id)
        _log.info("type personnel supprimé : %s (%s fichier(s))", type_id, n)
        return n


    def exporter_type_perso(self, type_id: str, chemin) -> Path:
        from yacm_engine import types_perso as tp
        f = tp.exporter(self.pack, type_id, chemin)
        _log.info("type personnel exporté : %s -> %s", type_id, f)
        return f


    def importer_type_perso(self, chemin) -> str:
        from yacm_engine import types_perso as tp
        nid = tp.importer(self.pack, chemin)
        _log.info("type personnel importé : %s depuis %s", nid, chemin)
        return nid
