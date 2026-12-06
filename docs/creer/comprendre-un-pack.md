---
titre: Comprendre un pack
parcours: creer
niveau: avancé
prerequis: avoir lu le glossaire
mots_cles: pack, type, style, variante, nœud, table
version_logiciel: 20261128-1843
---
# Comprendre un pack

**Objectif** : savoir de quoi est fait un pack avant de le modifier ou d'en écrire un.

## L'idée
YACM ne connaît aucun jeu. Un **pack** est un dossier qui dit : quel format ont les cartes, quels **types** existent (événement, trésor…), quelles **variantes** et quels **styles** les habillent, quelles images et polices utiliser, et dans quelles langues les textes sont fournis.

## Le dossier d'un pack
```
PACKS/<id>/
  pack.json      identité, format des cartes, réglages
  types/         un fichier par type de carte
  styles/        apparences prêtes à l'emploi
  images/        images du pack
  polices/       polices (.ttf, .otf)
  noeuds/        éléments de dessin propres au pack (facultatif)
  tables/        données du jeu (facultatif)
  degrades/      dégradés nommés proposés à l'utilisateur (facultatif)
  couleurs/      couleurs unies nommées proposées à l'utilisateur (facultatif)
  collections/   listes de choix partagées, enrichissables par l'utilisateur (facultatif)
  recettes/      éléments prêts à ajouter dans l'éditeur de type (facultatif)
  LANG/          traductions (facultatif)
  extensions/    outils Python, comme l'importeur XCF (facultatif)
```
Le pack *Warhammer Quest* est dans `PACKS/warhammer_quest/`. Un dégradé est un fichier `{nom, stops: [{pos, couleur}]}`, une couleur nommée un fichier `{nom, couleur}` (`#rrggbb`) ; `ordre` règle leur place dans le menu. Un pack d'exemple minimal, 52 cartes à jouer, est dans `exemples/cartes_classiques/`.

## Les notions
- **Type** : un graphe d'éléments dessinés du fond vers le dessus. Il fixe quels champs la carte propose.
- **Style** : des valeurs qui remplissent les éléments d'un type (couleurs, fonds…). Un style marqué « variante » apparaît comme point de départ dans le menu **Nouvelle carte**. Un style peut en **étendre** un autre pour ne répéter que ses différences.
- **Table** : des données (colonnes et lignes) qu'un élément lit d'après un autre élément, par exemple les caractéristiques d'un monstre d'après son niveau.
- **Série** : une carte modèle qui fabrique plusieurs cartes à partir de listes de valeurs.

## Où va ce que vous modifiez
Les fichiers de `USERDATA/PACKS/<id>/` passent **avant** ceux du pack : c'est votre espace. Vos types personnels sont rangés dans `USERDATA`, jamais dans le pack, et ne remplacent jamais un type du pack.

## Voir aussi
- [Copier et adapter un type](adapter-un-type.md)
- [Écrire un pack pas à pas](ecrire-un-pack.md)
