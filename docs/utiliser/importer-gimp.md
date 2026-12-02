---
titre: Importer des cartes depuis GIMP (XCF)
parcours: utiliser
niveau: avancé
prerequis: des fichiers .xcf du jeu, une extension autorisée
mots_cles: XCF, GIMP, importeur, extension
version_logiciel: 20261128-1834
---
# Importer des cartes depuis GIMP (XCF)

**Objectif** : créer des cartes à partir de fichiers GIMP aux gabarits du jeu.

## Avant de commencer
- Les fichiers sont des `.xcf` en 8 bits par canal, construits sur les gabarits du jeu.
- L'importeur est une **extension** : elle est désactivée par défaut. Ouvrez *Extensions › Gérer les extensions…*, activez-la et autorisez-la (l'extension livrée avec le pack est déjà autorisée une fois les extensions activées).

## Étapes
1. Ouvrez le deck qui recevra les cartes.
2. Menu *Extensions › Importeur XCF › Importer des cartes GIMP (XCF)…*. Si l'extension n'est pas encore active, ce sous-menu propose **Activer…** puis **Autoriser…**.
3. Choisissez vos fichiers. Dans la fenêtre, vérifiez la liste : les cartes incomplètes sont décochées et marquées « À VÉRIFIER », celles déjà importées « DÉJÀ IMPORTÉ ».
4. Validez : les cartes entrent dans le deck.

## Règles de nommage
`12-65.xcf` crée les cartes 12 et 65. `52-53-54_PART_3.xcf` crée trois cartes de la partie 3. Pour les sorts (nom `NIVEAU-NUMERO`), décochez « Une carte par numéro du nom de fichier ».

## Si ça ne marche pas
- « Type non reconnu » : les calques attendus manquent. La liste des calques par famille de cartes est dans l'archive [calques_requis](../archives/calques_requis.md).
- Le menu n'affiche que « Les extensions sont désactivées » ou **Activer…** / **Autoriser…** : activez et autorisez d'abord l'extension (*Extensions › Gérer les extensions…*).

## Voir aussi
- [Créer, ouvrir et enregistrer](creer-ouvrir-enregistrer.md)
