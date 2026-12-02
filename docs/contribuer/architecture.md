---
titre: Comprendre l'architecture du code
parcours: contribuer
niveau: avancé
prerequis: savoir lire du Python
mots_cles: architecture, moteur, application, pack, mixin
version_logiciel: 20261128-2018
---
# Comprendre l'architecture du code

**Objectif** : savoir où regarder pour chaque besoin.

## Les trois couches
| Couche | Dossier | Règle |
|---|---|---|
| Données d'un jeu | `PACKS/<pack>/` | JSON, images, et au besoin des nœuds Python propres au jeu |
| Moteur | `yacm_engine/` | Aucune notion de jeu (`tests/test_generique.py`), aucune dépendance à l'interface |
| Application | `yacm_app/` | Qt ; ne lit jamais un fichier de pack à la main : elle passe par le moteur ou par `Workspace` |

Chaque fichier a **une** responsabilité, annoncée par la première ligne de son docstring.

## Je veux changer…
| …ceci | …regarder ici |
|---|---|
| le rendu d'une carte | `yacm_engine/graph.py` ; un nœud : `yacm_engine/noeuds/<nœud>/` (`noeud.json` + `rendu.py`) |
| le dessin du texte, des dégradés | `yacm_engine/draw.py` ; API des nœuds : `yacm_engine/api.py` |
| l'ordre de dessin | `yacm_engine/ordre.py` et la `pile` du type |
| les styles et nouvelles cartes | `yacm_engine/styles.py` |
| les contrôles d'un pack | `yacm_engine/check.py` |
| les champs des onglets | `yacm_engine/uimodel.py` puis `yacm_app/interface.py` |
| les formats de fichiers | `yacm_engine/fichiers.py`, `yacm_engine/migrations.py` |
| l'historique | `yacm_engine/journal.py`, `yacm_app/espace/historique.py`, `yacm_app/historique.py` |
| les séries | `yacm_engine/series.py`, `yacm_app/serie_box.py` |
| « Appliquer à d'autres cartes » | `yacm_engine/appliquer.py`, `yacm_app/appliquer_dialog.py` |
| la confiance accordée au code | `yacm_engine/confiance.py`, `yacm_engine/extensions.py` |
| les types personnels | `yacm_engine/types_perso/`, `yacm_engine/recettes.py` |
| l'impression | `yacm_engine/impression.py`, `yacm_app/dialog_impression.py` |
| l'export de planches | `yacm_app/deck.py`, `yacm_app/dialogs/export.py` |
| les langues | `yacm_engine/i18n.py`, `yacm_engine/langues.py`, `tools/langues.py` |
| un message d'erreur | `yacm_app/erreurs.py` (`afficher_erreur`) |
| le thème | `yacm_app/ui.py` |

## L'application : deux objets
- **`Workspace`** (`yacm_app/workspace.py`) : le pack actif, les projets, les cartes, la configuration. Il hérite de mixins rangés dans `yacm_app/espace/` (un par métier). Pas d'interface Qt dans ces fichiers.
- **`MainWindow`** (`yacm_app/ui.py`) : la fenêtre. Elle hérite de mixins rangés dans `yacm_app/fenetre/` (barre d'outils, panneaux, rendu, galerie, fichiers, projets, éditeur de type, séries, historique…).
- Les boîtes de dialogue sont dans `yacm_app/dialogs/`.

## Trois parcours à connaître
1. **Rendu** : `fenetre/rendu.py` → `render_card` → évaluation du graphe du type → nœuds → pile de dessin → image et rapport d'avertissements.
2. **Enregistrer** : `fenetre/fichiers_ui.py` → `Workspace.save_card` → `fichiers.py` (archive zip) et une note au journal.
3. **Modifier un type** : action de `fenetre/editeur_type.py` → `types_perso` → `modifier_type()` (sauvegarde de sécurité, écriture, rechargement du pack ; en cas d'erreur rien n'est écrit).

## Voir aussi
- [Règles du dépôt et tests](regles-et-tests.md)
