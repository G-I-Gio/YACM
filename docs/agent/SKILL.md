---
titre: Travailler avec YACM (guide pour un agent IA)
parcours: agent
niveau: avancé
prerequis: avoir lu le glossaire
mots_cles: agent, skill, IA, automatisation, sécurité
version_logiciel: 20261129-1830
name: yacm
description: Aide à utiliser et faire évoluer YACM (Yet Another Card Maker, éditeur de cartes pour Tabletop Simulator) — créer un pack, ajouter une langue, importer des XCF, diagnostiquer un pack, vérifier un deck. À utiliser dès qu'une demande parle de YACM, de cartes .yacmcard / .yacmdeck, d'un pack ou de traduction du logiciel.
---
# Travailler avec YACM (guide pour un agent IA)

**Objectif** : donner à un agent IA le vocabulaire, les règles de sécurité et les outils pour travailler sur YACM sans ouvrir la fenêtre.

## Le logiciel en trois phrases
YACM est un éditeur de cartes en Python et Qt. Le **moteur** (`yacm_engine/`) ne connaît aucun jeu ; un **pack** (`PACKS/<id>/`) décrit un jeu ; l'**application** (`yacm_app/`) montre et pilote. Le vocabulaire exact est dans le [glossaire](../glossaire.md) : employez ces mots, sans synonyme.

## Règles de sécurité (à ne jamais enfreindre)
1. **Restez dans le dossier du dépôt.** N'écrivez jamais ailleurs. Si le dossier de déploiement contient un dossier `PYTHON`, ne le touchez pas.
2. **Ne touchez pas à `USERDATA/`** de l'utilisateur. Pour expérimenter, pointez la variable d'environnement `YACM_USERDATA` vers un dossier temporaire.
3. **N'autorisez jamais de code Python** pour l'utilisateur (extensions, packs externes) et ne modifiez pas `pack.json › extensions_exemptees` sans demande explicite : c'est son registre de confiance.
4. **Ne supprimez rien sans demande.** Préférez copier ; une modification de type passe par les fonctions du dépôt (sauvegarde de sécurité), pas par une édition directe.
5. **Une règle propre à un jeu va dans le pack**, jamais dans `yacm_engine/` (`tests/test_generique.py` le vérifie).
6. **Tout texte visible passe par `tr("…")`.** Ne réécrivez pas les bases des cliquets (`tests/qualite_base.json`, `tests/langues_base.json`) pour masquer un dépassement : corrigez le code.
7. **Ne lancez jamais deux fois `tests/run_all.py` en même temps** (dossiers temporaires partagés).

## Outils en ligne de commande
| Besoin | Commande |
|---|---|
| Dessiner une carte sans fenêtre | `python APP.py --render carte.yacmcard sortie.png [--x2]` |
| Contrôler des decks et cartes | `python tools/verifier_decks.py [--pack DOSSIER] fichier.yacmdeck …` (code 1 si exception ou avertissement) |
| Couverture d'une traduction | `python tools/langues.py <code> [--manquants] [--pack ID]` |
| Qualité du code | `python tools/qualite.py` |
| Documentation | `python tests/test_documentation.py` puis `python tools/doc_site.py` |
| Suite complète | `python tests/run_all.py` (environ quatre minutes) |
| Test d'installation | `python tools/verifier_installation.py` |
| Journal détaillé | `python APP.py --debug=tout` (écrit `debug.log`) |

## Recettes
- [Ajouter une langue](recettes/ajouter-une-langue.md)
- [Créer un pack pour un autre jeu](recettes/creer-un-pack.md)
- [Importer des cartes depuis des fichiers XCF](recettes/importer-des-xcf.md)
- [Diagnostiquer un pack ou un deck refusé](recettes/diagnostiquer.md)

## Méthode
1. Cherchez la réponse dans la documentation avant le code : [accueil](../index.md), puis la [référence](../reference/pack-json.md).
2. Pour toute modification, trouvez le bon fichier avec l'[architecture](../contribuer/architecture.md).
3. Vérifiez votre travail avec les outils ci-dessus, pas de mémoire ; rapportez ce qui a été vérifié et ce qui ne l'a pas été.
4. Ce qui demande un œil humain (rendu visuel, relecture d'une traduction, impression) est signalé à l'utilisateur comme à tester.
