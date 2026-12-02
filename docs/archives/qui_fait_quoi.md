# Qui fait quoi

Carte du code : pour chaque besoin, le fichier où regarder. Chaque fichier a **une** responsabilité, annoncée par la première ligne de son docstring. Le moteur (`yacm_engine/`) ne connaît aucun jeu et n'importe jamais l'interface ; l'application (`yacm_app/`) montre et pilote.

## Les trois couches
| Couche | Dossier | Règle |
|---|---|---|
| Données d'un jeu | `PACKS/<pack>/` | JSON + images + (au besoin) nœuds Python propres au jeu |
| Moteur | `yacm_engine/` | Aucune notion de jeu (`tests/test_generique.py`), aucune dépendance à l'interface (cliquet qualité) |
| Application | `yacm_app/` | Qt ; ne lit jamais un fichier de pack à la main : elle passe par le moteur ou par `Workspace` |

## Je veux changer…
| …ceci | …regarder ici |
|---|---|
| le rendu d'une carte | `yacm_engine/graph.py` (`render_card` : évalue le graphe, applique la pile de dessin et la marge) ; un nœud : `yacm_engine/noeuds/<nœud>/` (`noeud.json` + `rendu.py`) |
| le dessin du texte, des dégradés, des masques | `yacm_engine/draw.py` ; API des nœuds : `yacm_engine/api.py` |
| l'ordre de dessin | `yacm_engine/ordre.py` + `pile` du type (JSON) |
| les styles, nouvelles cartes, conversions de type | `yacm_engine/styles.py` |
| les contrôles d'un pack à l'ouverture | `yacm_engine/check.py` (une petite règle par contrôle) |
| les champs affichés dans Contenu / Style / Calques | `yacm_engine/uimodel.py` (modèle) puis `yacm_app/interface.py` (widgets) |
| les formats `.yacmcard` / `.yacmdeck`, leurs versions | `yacm_engine/fichiers.py`, `yacm_engine/migrations.py` |
| l'historique et l'annulation | `yacm_engine/journal.py` (données) · `yacm_app/espace/historique.py` · `yacm_app/fenetre/historique.py` · `yacm_app/historique.py` (onglet) |
| les séries | `yacm_engine/series.py` · `yacm_app/espace/series.py` · `yacm_app/dialogs/series.py` · `yacm_app/serie_box.py` · `yacm_app/fenetre/series_ui.py` |
| « Appliquer à d'autres cartes » | `yacm_engine/appliquer.py` (calcul des réglages et des cibles) · `yacm_app/appliquer_dialog.py` · `fenetre/series_ui.py` ; référence = carte à l'ouverture (`fenetre/etat.py::etat_de_reference`) |
| la confiance accordée au code Python | `yacm_engine/confiance.py` (un seul registre) · `yacm_engine/extensions.py` · `yacm_app/extensions_ui.py` · `fenetre/packs_ui.py` |
| les types de carte personnels (copie, éléments, import / export `.yacmtype`) | `yacm_engine/types_perso/` (voir plus bas) ; recettes d'éléments : `yacm_engine/recettes.py` + `yacm_engine/recettes/*.json` |
| l'impression (tailles, PDF, dos) | `yacm_engine/impression.py`, `yacm_engine/mise_en_page.py`, `yacm_app/dos_impression.py`, `yacm_app/dialog_impression.py` |
| l'export planche (Tabletop Simulator) | `yacm_app/deck.py`, `yacm_app/dialogs/export.py` |
| les langues de l'interface | `yacm_engine/i18n.py` + `DATA/LANG`, `PACKS/<pack>/LANG` (section `textes`) |
| la langue des cartes (textes imprimés) | `yacm_engine/langues.py` (section `cartes` de `PACKS/<pack>/LANG`) · `graph.py::_en_langue` · réglage par deck : `yacm_app/espace/projets.py::set_langue_cartes`, menu `fenetre/projets_ui.py` |
| la couverture des traductions | `tools/langues.py` · `tests/test_langues.py` (cliquet `tests/langues_base.json`) |
| un message d'erreur montré à l'utilisateur | `yacm_app/erreurs.py::afficher_erreur` (toujours elle : fenêtre + journal) |
| le thème Qt | `yacm_app/ui.py` (`QSS`, `apply_theme`) |

## L'application : deux objets, un fichier par métier
**`Workspace`** (`yacm_app/workspace.py`, 73 lignes) = pack actif + projets + cartes + configuration. Il hérite de 8 mixins de `yacm_app/espace/` : `packs`, `ressources` (images, polices, dégradés, couleurs, mentions), `types_carte`, `cartes`, `sessions`, `projets`, `series`, `historique`. Pas d'interface Qt dans ces fichiers (sauf ce qu'impose le rendu).

**`MainWindow`** (`yacm_app/ui.py`) = la fenêtre. Elle hérite de 15 mixins de `yacm_app/fenetre/` :
| Mixin | Métier |
|---|---|
| `construction` | barre d'outils, menus, raccourcis |
| `panneaux` | corps de la fenêtre : aperçu, galerie, onglets |
| `etat` | accès à la carte ouverte, géométrie, titre, styles |
| `calques`, `objets` | liste des calques, panneau de propriétés ; ajout, déplacement, suppression d'objets |
| `rendu`, `galerie` | aperçu et avertissements ; vignettes, renommage |
| `fichiers_ui`, `projets_ui`, `sessions_ui` | ouvrir / enregistrer ; projets ; sessions et récents |
| `packs_ui`, `editeur_type`, `series_ui`, `extensions_menu` | packs et code de confiance ; mode éditeur de type ; séries, appliquer, exports ; menu des extensions |
| `historique` | annuler / rétablir, sauvegarde de secours |

Les boîtes de dialogue sont dans `yacm_app/dialogs/` (une famille par fichier, noms réexportés par `__init__`).

## Types personnels (`yacm_engine/types_perso/`)
Toute modification d'un type passe par **`modifier_type()`** (`modification.py`) : lecture, sauvegarde de sécurité, écriture, rechargement du pack ; en cas d'erreur rien n'est écrit. Les réglages d'un élément passent par **`regler_element`** (`reglage.py` : un dispatcher et une fonction par réglage). Autres modules : `elements` (ajout / retrait), `lecture` (ce que voit l'éditeur), `ordre` (ordre d'affichage, éléments auxiliaires), `partage` + `archive` (import / export `.yacmtype`, tout vérifié avant d'écrire), `cycle` (copie, suppression), `versions`, `analyse`, `modele` (carte-modèle), `fichiers`.

## Trois parcours à connaître
1. **Rendu** : `fenetre/rendu.py::_do_render` → `yacm_engine.render_card(card, pack)` → évaluation du graphe type (`graph.py`) → nœuds (`noeuds/*/rendu.py`) → pile de dessin → image + rapport d'avertissements.
2. **Enregistrer** : `fenetre/fichiers_ui.py::action_save` → `Workspace.save_card` (`espace/cartes.py`) → `fichiers.py` (conteneur zip) + note au journal (`journal.py`).
3. **Modifier un type** : action de `fenetre/editeur_type.py` → `Workspace` (`espace/types_carte.py`) → `types_perso.regler_element` / `ajouter_element` → `modifier_type()` → `pack.reload()` → rafraîchissement de la fenêtre.
