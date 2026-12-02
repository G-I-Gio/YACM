---
titre: Ajouter ou compléter une langue
parcours: creer
niveau: avancé
prerequis: un pack ou l'application
mots_cles: traduction, langue, LANG, anglais, espagnol, lettrage
version_logiciel: 20261128-1843
---
# Ajouter ou compléter une langue

**Objectif** : traduire l'interface et les cartes d'un pack dans une nouvelle langue.

## Ce qui se traduit
- **L'interface de l'application** : `DATA/LANG/<code>.json`.
- **Le pack** : `PACKS/<pack>/LANG/<code>.json`, avec deux sections : `textes` (noms et libellés montrés dans l'interface) et `cartes` (textes **imprimés sur les cartes**).
- **Vos propres traductions** : `USERDATA/LANG/<code>.json` (même forme), prioritaires.

Le français est la langue d'origine : les clés sont les textes français ; un texte non traduit reste en français. Un texte n'est remplacé que s'il est égal, en entier, à une clé ; ce que vous tapez vous-même n'est jamais traduit.

## Étapes
1. Copiez `LANG/en.json` en `LANG/<code>.json` (code à deux lettres : `de`, `it`…) dans l'application et dans le pack.
2. Traduisez les valeurs, pas les clés. Les mots de jeu officiels viennent des livrets de règles de la langue visée.
3. Déclarez la langue dans `pack.json` :
   `"langues": [{"code": "de", "nom": "Deutsch", "etat": "a_relire"}]`
   `etat` vaut `complete`, `partielle` ou `a_relire` ; une langue non complète est marquée « (beta) » dans le choix de langue.
4. **Images avec lettrage** : si une image porte du texte (bandeaux, médaillons), fournissez une variante (`x.png` → `x.de.png`) et déclarez-la dans `cartes` : `"FONDS/x.png": "FONDS/x.de.png"`.
5. Ajoutez les clés `classe.nom.<id>` et `classe.initiale.<id>` pour les restrictions de classe.
6. **Mesurer** : `python tools/langues.py de` donne la couverture de l'interface, du pack et des cartes ; `--manquants` liste ce qui reste. Le test `tests/test_langues.py` bloque l'ajout dans le code d'un texte visible sans `tr()`.
7. Relancez YACM, choisissez la langue, ouvrez des cartes de chaque type et vérifiez qu'aucun texte ne déborde de sa zone.

## Résultat attendu
La langue apparaît dans le bouton **Langue** et dans **Langue des cartes**. Les cartes d'un deck en **Automatique** suivent la langue de l'interface.

## Si ça ne marche pas
- La langue n'apparaît pas pour les cartes : elle doit être déclarée dans `pack.json › langues`.
- Un texte reste en français : la clé ne correspond pas exactement (espaces, apostrophes, majuscules).
- Un texte déborde : prenez un mot plus court (comme « HA ENEMIGO » en espagnol).

## Voir aussi
- [Choisir la langue](../utiliser/langue.md)
