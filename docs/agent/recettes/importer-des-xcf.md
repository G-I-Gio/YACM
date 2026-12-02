---
titre: Recette : importer des cartes depuis des fichiers XCF
parcours: agent
niveau: avancé
prerequis: guide agent
mots_cles: XCF, GIMP, importeur, extension, recette
version_logiciel: 20261129-1830
---
# Recette : importer des cartes depuis des fichiers XCF

**Objectif** : préparer et contrôler un import de fichiers GIMP vers un deck.

## Avant de commencer
L'importeur est une **extension** : l'utilisateur doit l'avoir activée et autorisée lui-même (*Extensions › Gérer les extensions…*). Ne l'autorisez pas à sa place. Lisez [Importer des cartes depuis GIMP](../../utiliser/importer-gimp.md) et la liste des calques attendus dans l'archive [calques_requis](../../archives/calques_requis.md).

## Étapes
1. Vérifiez que les fichiers sont en **8 bits par canal** et nommés selon les règles (`12-65.xcf`, `52-53-54_PART_3.xcf`).
2. Vérifiez les calques de chaque famille contre la liste attendue ; signalez les calques manquants avant l'import.
3. Faites faire l'import par l'utilisateur dans la fenêtre : les cartes incomplètes y sont décochées et marquées « À VÉRIFIER ».
4. Contrôlez le deck obtenu : `python tools/verifier_decks.py deck.yacmdeck` (code 1 : exceptions ou avertissements, par exemple une image introuvable ou un texte qui déborde).

## Résultat attendu
Un deck sans exception de rendu, ni avertissement non expliqué.

## À signaler à l'utilisateur
Les cartes marquées « À VÉRIFIER », et la comparaison visuelle avec les fichiers GIMP d'origine.

## Voir aussi
- [Limites connues](../../reference/limites-connues.md)
