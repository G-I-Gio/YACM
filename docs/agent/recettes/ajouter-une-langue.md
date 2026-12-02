---
titre: Recette : ajouter une langue
parcours: agent
niveau: avancé
prerequis: guide agent
mots_cles: traduction, langue, LANG, recette
version_logiciel: 20261129-1830
---
# Recette : ajouter une langue

**Objectif** : fournir une nouvelle langue pour l'interface et pour les cartes d'un pack.

## Avant de commencer
Lisez [Ajouter ou compléter une langue](../../creer/ajouter-une-langue.md). Si vous ne connaissez pas assez la langue, **dites-le** : proposez un état `a_relire` et demandez une relecture humaine.

## Étapes
1. **Mesure de départ** : `python tools/langues.py en` donne la forme attendue (nombre de textes de l'interface, du pack et des cartes).
2. **Interface** : copiez `DATA/LANG/en.json` en `DATA/LANG/<code>.json` ; traduisez les valeurs (jamais les clés) ; ajoutez `"_etat": "a_relire"`.
3. **Pack** : copiez `PACKS/<pack>/LANG/en.json` en `<code>.json` (sections `textes` et `cartes`, plus les clés `classe.nom.<id>` et `classe.initiale.<id>`). Reprenez les mots de jeu des livrets officiels de la langue.
4. **Déclaration** : ajoutez la langue dans `pack.json › langues` avec `"etat": "a_relire"`.
5. **Images à lettrage** : régénérez une variante `x.<code>.png` de chaque image qui porte du texte (liste : les clés d'image de la section `cartes` de `en.json`) et déclarez-la.
6. **Mesure finale** : `python tools/langues.py <code> --manquants` doit afficher 100 % ; sinon complétez.
7. **Rendu** : dessinez des cartes de chaque type dans la nouvelle langue ; un texte qui déborde se raccourcit (voir le glossaire de la langue).
8. **Tests** : `python tests/test_langues.py` puis la suite complète.

## Résultat attendu
La langue apparaît dans le bouton **Langue** et dans **Langue des cartes**, marquée « (beta) ».

## À signaler à l'utilisateur
La relecture de la traduction, et la vérification visuelle des cartes et des images.

## Voir aussi
- [Choisir la langue](../../utiliser/langue.md)
